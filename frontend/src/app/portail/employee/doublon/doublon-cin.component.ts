import { ChangeDetectionStrategy, Component, computed, input, model } from '@angular/core';

import { MessageComponent } from '../../../shared/ui/message/message.component';
import { FicheProche } from '../models/employee.model';

/**
 * Doublon probable : le CIN d'un nouvel employé est à un caractère près d'un CIN connu (KAN-372). Montre la fiche
 * ressemblante avant la création, dans les trois imports qui créent des fiches ; la case confirme deux personnes
 * différentes, et le serveur refuse la création sans elle.
 */
@Component({
  selector: 'app-doublon-cin',
  imports: [MessageComponent],
  template: `
    <stp-message severity="warn" [text]="avis()" />
    <ul class="app-wizard__liste">
      @for (f of fiches(); track f.cin) {
        <li>
          @if (f.employeId) {
            <a [href]="'/employees/' + f.employeId" target="_blank" rel="noopener">{{ f.nomPrenom }}</a>
          } @else {
            <strong>{{ f.nomPrenom ?? 'Sans nom' }}</strong>
          }
          <small> CIN {{ f.cin }}@if (f.numeroLigne) { · ligne {{ f.numeroLigne }} du fichier }</small>
        </li>
      }
    </ul>
    <label class="app-check">
      <input type="checkbox" class="stp-checkbox" [checked]="confirme()" (change)="confirme.set(!confirme())" />
      <span>Ce sont deux personnes différentes, le CIN {{ cin() }} est exact</span>
    </label>
  `,
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class DoublonCinComponent {
  readonly cin = input.required<string>();
  readonly fiches = input.required<readonly FicheProche[]>();
  readonly confirme = model(false);
  protected readonly avis = computed(
    () => `Doublon probable : le CIN ${this.cin()} est à un caractère près d’un CIN connu. Si c’est la même personne, corrigez le CIN dans le fichier et rechargez-le.`
  );
}
