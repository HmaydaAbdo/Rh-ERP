import { DecimalPipe, NgTemplateOutlet } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { finalize } from 'rxjs';

import { AuthService } from '../../../core/auth/services/auth.service';
import { ButtonComponent } from '../../../shared/ui/button/button.directive';
import { ConfirmDialogService, NotificationService } from '../../../shared/ui/feedback/feedback.service';
import { MenuAction, MenuButtonComponent } from '../../../shared/ui/menu/menu-button.component';
import { MessageComponent } from '../../../shared/ui/message/message.component';
import { OngletDirective, OngletsComponent } from '../../../shared/ui/onglets/onglets.component';
import { ListesVisitees } from '../../../shared/ui/retour/listes-visitees.service';
import { RetourComponent } from '../../../shared/ui/retour/retour.component';
import { AuditHistoriqueComponent } from '../../audit/historique/audit-historique.component';
import { Paie } from '../models/paie.model';
import { estPayeHorsPaie, LIBELLE_HORS_PAIE, libellePeriode } from '../paie-format';
import { PaieService } from '../services/paie.service';

/**
 * Un bulletin : un en-tête stable (employé, mois, affectation, actions), les montants, les jours et l'affectation du mois. Le salaire total
 * est celui du bulletin, saisi ou importé : l'écran ne le recalcule pas. L'historique, avec le droit d'audit, est un onglet tenu dans l'URL.
 */
@Component({
  selector: 'app-paie-detail',
  imports: [RouterLink, NgTemplateOutlet, AuditHistoriqueComponent, DecimalPipe, ButtonComponent, MenuButtonComponent, MessageComponent, OngletsComponent, OngletDirective, RetourComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './paie-detail.component.html'
})
export class PaieDetailComponent {
  private readonly authService = inject(AuthService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly paieService = inject(PaieService);
  private readonly confirmation = inject(ConfirmDialogService);
  private readonly notifications = inject(NotificationService);
  private readonly listes = inject(ListesVisitees);
  private readonly destroyRef = inject(DestroyRef);

  protected readonly libellePeriode = libellePeriode;
  protected readonly estPayeHorsPaie = estPayeHorsPaie;
  protected readonly libelleHorsPaie = LIBELLE_HORS_PAIE;
  protected readonly canWrite = computed(() => this.authService.hasPermission('PAIE_WRITE') && this.authService.hasPermission('EMPLOYEE_UPDATE'));
  protected readonly canViewHistory = computed(() => this.authService.hasPermission('AUDIT_READ'));
  protected readonly autresActions = computed<MenuAction[]>(() => [
    ...(this.authService.hasPermission('EMPLOYEE_READ')
      ? [{ label: 'Voir la fiche de l’employé', icon: 'user', command: () => void this.router.navigate(['/employees', this.paie()!.employee.id]) }]
      : []),
    ...(this.authService.hasPermission('PAIE_DELETE') ? [{ label: 'Supprimer le bulletin', icon: 'trash-2', danger: true, command: () => this.supprimer() }] : [])
  ]);

  protected readonly onglet = signal(this.route.snapshot.queryParamMap.get('onglet'));
  protected readonly paie = signal<Paie | null>(null);
  protected readonly loading = signal(false);
  protected readonly erreur = signal(false);

  constructor() {
    this.charger();
  }

  protected charger(): void {
    const id = Number(this.route.snapshot.paramMap.get('id'));
    this.loading.set(true);
    this.erreur.set(false);
    this.paieService.getById(id).pipe(takeUntilDestroyed(this.destroyRef), finalize(() => this.loading.set(false))).subscribe({
      next: (paie) => this.paie.set(paie),
      error: () => this.erreur.set(true)
    });
  }

  /** L'onglet ouvert est dans l'URL (lien, rechargement), sans créer d'étape dans l'historique du navigateur. */
  protected ouvrirOnglet(id: string | null): void {
    this.onglet.set(id);
    void this.router.navigate([], { relativeTo: this.route, replaceUrl: true, queryParams: { onglet: id }, queryParamsHandling: 'merge' });
  }

  private supprimer(): void {
    const paie = this.paie()!;
    this.confirmation.confirm({
      header: 'Supprimer ce bulletin',
      message: `Confirmez-vous la suppression du bulletin de ${paie.employee.nomPrenom} (${libellePeriode(paie.periode)}) ?`,
      acceptLabel: 'Supprimer',
      rejectLabel: 'Annuler',
      accept: () =>
        this.paieService.delete(paie.id).subscribe(() => {
          this.notifications.add({ severity: 'success', summary: 'Bulletin supprimé', life: 4000 });
          void this.router.navigateByUrl(this.listes.adresse('/paie'));
        })
    });
  }
}
