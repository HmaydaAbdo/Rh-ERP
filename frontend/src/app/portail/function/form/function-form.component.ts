import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { form, FormField, FormRoot, maxLength, required } from '@angular/forms/signals';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';

import { NotificationService } from '../../../shared/ui/feedback/feedback.service';
import { focaliserPremiereErreur } from '../../../shared/forms/focus-first-error';
import { attendreEnregistrement } from '../../../shared/forms/soumission';
import { ButtonComponent } from '../../../shared/ui/button/button.directive';
import { FieldErrorComponent } from '../../../shared/ui/field-error/field-error.component';
import { IconComponent } from '../../../shared/ui/icon/icon.component';
import { FunctionService } from '../services/function.service';

@Component({
  selector: 'app-function-form',
  imports: [FormField, FormRoot, RouterLink, ButtonComponent, FieldErrorComponent, IconComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './function-form.component.html'
})
export class FunctionFormComponent {
  private readonly functionService = inject(FunctionService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly messageService = inject(NotificationService);

  private readonly functionId = signal<number | null>(null);
  private readonly version = signal<number | null>(null);
  protected readonly isEditMode = computed(() => this.functionId() !== null);

  private readonly modele = signal({ abreviation: '', libelle: '' });
  protected readonly form = form(
    this.modele,
    (chemin) => {
      required(chemin.abreviation, { message: 'L’abréviation est obligatoire.' });
      maxLength(chemin.abreviation, 100, { message: 'L’abréviation ne dépasse pas 100 caractères.' });
      maxLength(chemin.libelle, 255, { message: 'Le libellé ne dépasse pas 255 caractères.' });
    },
    { submission: { action: () => this.enregistrer(), onInvalid: (formulaire) => focaliserPremiereErreur(formulaire) } }
  );

  constructor() {
    const idParam = this.route.snapshot.paramMap.get('id');
    if (idParam) {
      const id = Number(idParam);
      this.functionId.set(id);
      this.functionService.getById(id).subscribe((fonction) => {
        this.version.set(fonction.version);
        this.modele.set({ abreviation: fonction.abreviation, libelle: fonction.libelle ?? '' });
      });
    }
  }

  private async enregistrer(): Promise<void> {
    const { abreviation, libelle } = this.modele();
    const dto = { abreviation, libelle: libelle.trim() || null };
    const id = this.functionId();

    const fonction = await attendreEnregistrement(id !== null ? this.functionService.update(id, { ...dto, version: this.version()! }) : this.functionService.create(dto));
    if (!fonction) {
      return;
    }
    this.messageService.add({
      severity: 'success',
      summary: id !== null ? 'Fonction modifiée' : 'Fonction créée',
      life: 4000
    });
    this.form().reset();
    this.router.navigate(['/functions', fonction.id]);
  }
}
