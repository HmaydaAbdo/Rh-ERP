import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { DecimalPipe } from '@angular/common';
import { FormField, FormRoot, form, min, required } from '@angular/forms/signals';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { finalize } from 'rxjs';

import { LazySelectComponent } from '../../../shared/ui/lazy-select/lazy-select.component';
import { MessageComponent } from '../../../shared/ui/message/message.component';
import { MonthInputComponent } from '../../../shared/ui/month-input/month-input.component';
import { ButtonComponent } from '../../../shared/ui/button/button.directive';
import { FieldErrorComponent } from '../../../shared/ui/field-error/field-error.component';
import { IconComponent } from '../../../shared/ui/icon/icon.component';
import { NumberInputComponent } from '../../../shared/ui/number-input/number-input.component';
import { arrondirDemiBas } from '../../../shared/utils/arrondi-nombre';
import { ChantierReferenceService } from '../../../shared/reference-data/chantier-reference.service';
import { EmployeeReferenceService } from '../../../shared/reference-data/employee-reference.service';
import { EmployeeDroits } from '../../employee/models/employee-droits';
import { HeuresSuppCumulComponent } from '../cumul/heures-supp-cumul.component';
import { HeuresSupp, HeuresSuppConfirmations, HeuresSuppCumulMois } from '../models/heures-supp.model';
import { HeuresSuppService } from '../services/heures-supp.service';

interface SaisieHeuresSupp {
  employeeId: number | null;
  periode: Date | null;
  chantierId: number | null;
  heuresSupplementaires: number | null;
  forfaitDh: number | null;
}

function periodeDate(periode: string): Date {
  const [annee, mois] = periode.split('-').map(Number);
  return new Date(annee, mois - 1, 1);
}

function periodeTexte(periode: Date | null): string | null {
  return periode ? `${periode.getFullYear()}-${String(periode.getMonth() + 1).padStart(2, '0')}` : null;
}

@Component({
  selector: 'app-heures-supp-form',
  imports: [DecimalPipe, FormField, FormRoot, RouterLink, LazySelectComponent, MessageComponent, MonthInputComponent, ButtonComponent, FieldErrorComponent, IconComponent, NumberInputComponent, HeuresSuppCumulComponent],
  templateUrl: './heures-supp-form.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class HeuresSuppFormComponent {
  protected readonly employes = inject(EmployeeReferenceService);
  protected readonly chantiers = inject(ChantierReferenceService);
  protected readonly loading = signal(false);
  protected readonly saving = signal(false);
  protected readonly erreur = signal<string | null>(null);
  protected readonly ligne = signal<HeuresSupp | null>(null);
  protected readonly id = signal<number | null>(null);
  private readonly droits = inject(EmployeeDroits);
  protected readonly peutCompleterSalaire = computed(() => this.droits.peutModifier() && this.droits.ecrit('REMUNERATION'));
  protected readonly salaire = signal<number | null>(null);
  private readonly avertissement = signal<{ message: string; saisie: SaisieHeuresSupp } | null>(null);
  /** Les confirmations déjà données pour cette saisie : le serveur peut demander la seconde après la première. */
  private confirmations: { reponses: HeuresSuppConfirmations; saisie: SaisieHeuresSupp } | null = null;
  private readonly cumul = signal<{ mois: HeuresSuppCumulMois; saisie: SaisieHeuresSupp } | null>(null);
  protected readonly autreChantier = computed(() => {
    const cumul = this.cumul();
    return cumul && cumul.saisie === this.modele() ? cumul.mois : null;
  });
  /** L'avertissement ne vaut que pour la saisie qui l'a provoqué : changer d'employé ou d'heures le retire. */
  protected readonly montantNul = computed(() => {
    const avertissement = this.avertissement();
    return avertissement && avertissement.saisie === this.modele() ? avertissement.message : null;
  });
  protected readonly edition = computed(() => this.id() !== null);

  private readonly modele = signal<SaisieHeuresSupp>({
    employeeId: null,
    periode: new Date(new Date().getFullYear(), new Date().getMonth(), 1),
    chantierId: null,
    heuresSupplementaires: null,
    forfaitDh: null
  });
  readonly form = form(this.modele, (chemin) => {
    required(chemin.employeeId, { message: 'Choisissez un employé.' });
    required(chemin.periode, { message: 'Choisissez un mois.' });
    required(chemin.chantierId, { message: 'Choisissez un chantier.' });
    min(chemin.heuresSupplementaires, 0, { message: 'Les heures ne peuvent pas être négatives.' });
    min(chemin.forfaitDh, 0, { message: 'Le forfait ne peut pas être négatif.' });
  });

  private readonly service = inject(HeuresSuppService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);

  constructor() {
    const id = Number(this.route.snapshot.paramMap.get('id'));
    if (Number.isInteger(id) && id > 0) {
      this.id.set(id);
      this.charger(id);
    }
  }

  protected charger(id: number): void {
    this.loading.set(true);
    this.service.get(id).pipe(finalize(() => this.loading.set(false))).subscribe({
      next: (ligne) => {
        this.ligne.set(ligne);
        this.modele.set({ employeeId: ligne.employeeId, periode: periodeDate(ligne.periode), chantierId: ligne.chantierId,
          heuresSupplementaires: ligne.heuresSupplementaires, forfaitDh: ligne.forfaitDh });
      },
      error: () => this.erreur.set('Cette ligne n’a pas pu être chargée. Revenez à la liste et réessayez.')
    });
  }

  protected completerEtEnregistrer(): void {
    const salaire = this.salaire();
    if (salaire === null || salaire <= 0) return;
    this.enregistrer({ salaireDh: salaire });
  }

  protected enregistrer(reponse: HeuresSuppConfirmations = {}): void {
    if (this.modele().heuresSupplementaires === null && this.modele().forfaitDh === null) {
      this.erreur.set('Saisissez des heures supplémentaires ou un forfait.');
      return;
    }
    if (!this.form().valid()) {
      this.form().markAsTouched();
      return;
    }
    const saisie = this.modele();
    const periode = periodeTexte(saisie.periode);
    if (!periode || saisie.employeeId === null || saisie.chantierId === null) return;
    const reponses = { ...(this.confirmations?.saisie === saisie ? this.confirmations.reponses : {}), ...reponse };
    this.confirmations = { reponses, saisie };
    this.erreur.set(null);
    this.saving.set(true);
    const heuresSupplementaires = saisie.heuresSupplementaires === null ? null : arrondirDemiBas(saisie.heuresSupplementaires);
    const forfaitDh = saisie.forfaitDh === null ? null : arrondirDemiBas(saisie.forfaitDh);
    const requete = this.ligne()
      ? this.service.modifier(this.ligne()!.id, { version: this.ligne()!.version, heuresSupplementaires, forfaitDh, ...reponses })
      : this.service.creer({ employeeId: saisie.employeeId, periode, chantierId: saisie.chantierId, heuresSupplementaires, forfaitDh, ...reponses });
    requete.pipe(finalize(() => this.saving.set(false))).subscribe({
      next: () => {
        this.form().reset();
        void this.router.navigate(['/heures-supp'], { queryParams: { periode } });
      },
      error: (e: { status?: number; error?: { message?: string; details?: HeuresSuppCumulMois } }) => {
        const message = e.error?.message;
        if (e.status === 409 && e.error?.details?.deja) {
          this.avertissement.set(null);
          this.cumul.set({ mois: e.error.details, saisie });
          return;
        }
        if (e.status === 409 && message?.includes('salaire à compléter')) {
          this.salaire.set(null);
          this.avertissement.set({ message, saisie });
          return;
        }
        this.erreur.set(message ?? 'La ligne n’a pas pu être enregistrée. Vérifiez la paie du mois, les doublons et les valeurs saisies.');
      }
    });
  }
}
