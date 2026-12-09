import { ChangeDetectionStrategy, Component, computed, effect, inject, input, model, output, untracked } from '@angular/core';

import { ButtonComponent } from '../../../shared/ui/button/button.directive';
import { DialogComponent } from '../../../shared/ui/dialog/dialog.component';
import { IconComponent } from '../../../shared/ui/icon/icon.component';
import { StepperComponent } from '../../../shared/ui/stepper/stepper.component';
import { WizardStateComponent } from '../../../shared/ui/wizard-state/wizard-state.component';
import { MessageComponent } from '../../../shared/ui/message/message.component';
import { DateInputComponent } from '../../../shared/ui/date-input/date-input.component';
import { SelectComponent } from '../../../shared/ui/select/select.component';
import { MonthInputComponent } from '../../../shared/ui/month-input/month-input.component';
import { MOTIFS_SORTIE } from '../../employee/models/employee.model';
import { PaieImportEtapeControleComponent } from './etapes/controle-etape.component';
import { fichierChoisi, PaieImportStore } from './paie-import.store';

/**
 * Assistant d'import de la paie en quatre étapes : fichier, contrôle, départs, import (voir `PaieImportStore`). L'étape
 * « Contrôle » est un composant à part (`etapes/`) ; cette coque porte la fenêtre, le bandeau d'étapes, les autres étapes
 * et le pied. L'import n'est proposé qu'une fois le fichier en accord avec les fiches.
 */
@Component({
  selector: 'app-paie-import-wizard',
  imports: [StepperComponent, WizardStateComponent, ButtonComponent, DialogComponent, IconComponent, MessageComponent, MonthInputComponent, PaieImportEtapeControleComponent, DateInputComponent, SelectComponent],
  providers: [PaieImportStore],
  templateUrl: './paie-import-wizard.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class PaieImportWizardComponent {
  readonly visible = model(false);
  /** Mois déjà importés (information de la page) : le mois à importer reste au choix de l'utilisateur. */
  readonly periodes = input<string[]>([]);
  /** Un import a réussi : la page recharge la vue. */
  readonly importe = output<void>();

  protected readonly store = inject(PaieImportStore);
  protected readonly etapesStepper = computed(() => this.store.etapes.map((id) => ({ id, libelle: this.store.libelleEtapes[id] })));

  constructor() {
    effect(() => {
      if (this.visible()) {
        untracked(() => this.store.ouvrir());
      }
    });
  }

  /** Un import en cours ne se ferme pas. */
  protected setVisible(valeur: boolean): void {
    if (!valeur && this.store.etat() === 'import') {
      return;
    }
    this.visible.set(valeur);
  }

  protected surFichier(evenement: Event): void {
    const fichier = fichierChoisi(evenement);
    if (fichier) {
      this.store.analyser(fichier);
    }
  }

  protected importer(): void {
    this.store.importer(() => this.importe.emit());
  }

  protected readonly motifsDepart = MOTIFS_SORTIE.map((m) => ({ label: m, value: m }));

  protected coche(evenement: Event): boolean {
    return (evenement.target as HTMLInputElement).checked;
  }
}
