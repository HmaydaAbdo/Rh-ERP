import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { form, FormField, FormRoot, maxLength, required } from '@angular/forms/signals';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';

import { focaliserPremiereErreur } from '../../../shared/forms/focus-first-error';
import { attendreEnregistrement } from '../../../shared/forms/soumission';
import { ButtonComponent } from '../../../shared/ui/button/button.directive';
import { NotificationService } from '../../../shared/ui/feedback/feedback.service';
import { FieldErrorComponent } from '../../../shared/ui/field-error/field-error.component';
import { IconComponent } from '../../../shared/ui/icon/icon.component';
import { SelectComponent } from '../../../shared/ui/select/select.component';
import { GENRE_DIRECTEUR_OPTIONS, GenreDirecteur } from '../models/banque.model';
import { BanqueService } from '../services/banque.service';

@Component({
  selector: 'app-banque-form',
  imports: [FormField, FormRoot, RouterLink, ButtonComponent, FieldErrorComponent, IconComponent, SelectComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './banque-form.component.html'
})
export class BanqueFormComponent {
  private readonly banqueService = inject(BanqueService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly messageService = inject(NotificationService);

  private readonly banqueId = signal<number | null>(null);
  private readonly version = signal<number | null>(null);
  protected readonly isEditMode = computed(() => this.banqueId() !== null);
  protected readonly genreOptions = GENRE_DIRECTEUR_OPTIONS;

  private readonly modele = signal<{ nom: string; sigle: string; genreDirecteur: GenreDirecteur | null }>({ nom: '', sigle: '', genreDirecteur: null });
  protected readonly form = form(
    this.modele,
    (chemin) => {
      required(chemin.nom, { message: 'Le nom est obligatoire.' });
      maxLength(chemin.nom, 150, { message: 'Le nom ne dépasse pas 150 caractères.' });
      required(chemin.sigle, { message: 'Le sigle est obligatoire.' });
      maxLength(chemin.sigle, 30, { message: 'Le sigle ne dépasse pas 30 caractères.' });
    },
    { submission: { action: () => this.enregistrer(), onInvalid: (formulaire) => focaliserPremiereErreur(formulaire) } }
  );

  constructor() {
    const idParam = this.route.snapshot.paramMap.get('id');
    if (idParam) {
      const id = Number(idParam);
      this.banqueId.set(id);
      this.banqueService.getById(id).subscribe((banque) => {
        this.version.set(banque.version);
        this.modele.set({ nom: banque.nom, sigle: banque.sigle, genreDirecteur: banque.genreDirecteur });
      });
    }
  }

  private async enregistrer(): Promise<void> {
    const dto = this.modele();
    const id = this.banqueId();
    const banque = await attendreEnregistrement(id !== null ? this.banqueService.update(id, { ...dto, version: this.version()! }) : this.banqueService.create(dto));
    if (!banque) {
      return;
    }
    this.messageService.add({ severity: 'success', summary: id !== null ? 'Banque modifiée' : 'Banque créée', life: 4000 });
    this.form().reset();
    this.router.navigate(['/banks', banque.id]);
  }
}
