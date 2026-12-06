import { ChangeDetectionStrategy, Component, computed, effect, inject, input, model, output, signal, untracked } from '@angular/core';
import { finalize } from 'rxjs';

import { ButtonComponent } from '../../../shared/ui/button/button.directive';
import { DialogComponent } from '../../../shared/ui/dialog/dialog.component';
import { NotificationService } from '../../../shared/ui/feedback/feedback.service';
import { MessageComponent } from '../../../shared/ui/message/message.component';
import { EmployeeDroits } from '../models/employee-droits';
import { Employee, EmployeeSuppressionBilan } from '../models/employee.model';
import { EmployeeService } from '../services/employee.service';
import { EmployeeSortieComponent } from '../sortie/employee-sortie.component';

function compter(n: number, un: string, plusieurs: string): string | null {
  return n ? `${n} ${n === 1 ? un : plusieurs}` : null;
}

/**
 * Supprimer une fiche (KAN-330), partagée par la liste et la fiche. Le bilan est lu avant toute confirmation : une fiche avec
 * un historique (bulletins, heures supplémentaires, sorties) n'est jamais supprimée, et pour un employé en poste la fenêtre
 * propose d'enregistrer sa sortie sur place (conventions/frontend.md, « L'action se termine là où elle commence »). Une fiche
 * créée par erreur se supprime ; ses comptes de connexion sont détachés (ils restent dans Comptes).
 */
@Component({
  selector: 'app-employee-suppression',
  imports: [DialogComponent, ButtonComponent, MessageComponent, EmployeeSortieComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <stp-dialog header="Supprimer l’employé" width="480px" [(open)]="open">
      @if (employee(); as employe) {
        @if (erreur()) {
          <stp-message severity="error" text="Impossible de vérifier la fiche. Fermez la fenêtre et réessayez." />
        } @else if (bilan(); as b) {
          @if (historique(); as porte) {
            <p><strong>{{ employe.nomPrenom }}</strong> a {{ porte }} : la fiche ne peut pas être supprimée, son historique doit rester.</p>
            @if (b.statut === 'ACTIF') {
              @if (droits.peutSortir()) {
                <p>Pour un départ, enregistrez sa sortie : la fiche passe « Sorti » et son historique est conservé.</p>
              } @else {
                <p>Pour un départ, sa sortie doit être enregistrée par une personne qui a le droit « Sortie ».</p>
              }
            } @else {
              <p>L’employé est déjà sorti : il n’y a rien d’autre à faire.</p>
            }
          } @else {
            <p>Supprimer définitivement la fiche de <strong>{{ employe.nomPrenom }}</strong> ? Elle n’a aucun historique (créée par erreur).</p>
            @if (b.comptes.length) {
              <p>Le compte de connexion « {{ b.comptes.join(', ') }} » sera détaché de cette fiche. Il reste dans Comptes.</p>
            }
          }
        } @else {
          <p>Vérification de la fiche…</p>
        }
        <div class="flex justify-end gap-2 mt-4">
          <button stp-button type="button" variant="secondary" (click)="open.set(false)">{{ bilan()?.supprimable ? 'Annuler' : 'Fermer' }}</button>
          @if (bilan(); as b) {
            @if (b.supprimable) {
              <button stp-button type="button" variant="danger" [loading]="enCours()" (click)="supprimer(employe)">Supprimer</button>
            } @else if (b.statut === 'ACTIF' && droits.peutSortir()) {
              <button stp-button type="button" icon="log-out" (click)="ouvrirSortie()">Enregistrer sa sortie</button>
            }
          }
        </div>
      }
    </stp-dialog>
    <app-employee-sortie [employee]="employee()" [(open)]="sortieOuverte" (sorti)="sorti.emit($event)" />
  `
})
export class EmployeeSuppressionComponent {
  readonly open = model(false);
  readonly employee = input<Employee | null>(null);
  readonly supprime = output<void>();
  /** La sortie enregistrée à la place de la suppression. */
  readonly sorti = output<Employee>();

  protected readonly droits = inject(EmployeeDroits);
  private readonly service = inject(EmployeeService);
  private readonly notifications = inject(NotificationService);

  protected readonly bilan = signal<EmployeeSuppressionBilan | null>(null);
  protected readonly erreur = signal(false);
  protected readonly enCours = signal(false);
  protected readonly sortieOuverte = signal(false);

  protected readonly historique = computed(() => {
    const b = this.bilan();
    if (!b) {
      return null;
    }
    const parties = [
      compter(b.bulletins, 'bulletin de paie', 'bulletins de paie'),
      compter(b.heuresSupp, 'ligne d’heures supplémentaires', 'lignes d’heures supplémentaires'),
      compter(b.sorties, 'sortie', 'sorties')
    ].filter((p): p is string => p !== null);
    if (!parties.length) {
      return null;
    }
    return parties.length === 1 ? parties[0] : `${parties.slice(0, -1).join(', ')} et ${parties[parties.length - 1]}`;
  });

  constructor() {
    effect(() => {
      const employe = this.employee();
      if (this.open() && employe) {
        untracked(() => this.verifier(employe));
      }
    });
  }

  protected ouvrirSortie(): void {
    this.open.set(false);
    this.sortieOuverte.set(true);
  }

  private verifier(employe: Employee): void {
    this.bilan.set(null);
    this.erreur.set(false);
    this.service.bilanSuppression(employe.id).subscribe({
      next: (bilan) => this.bilan.set(bilan),
      error: () => this.erreur.set(true)
    });
  }

  protected supprimer(employe: Employee): void {
    const comptes = this.bilan()?.comptes ?? [];
    this.enCours.set(true);
    this.service
      .delete(employe.id)
      .pipe(finalize(() => this.enCours.set(false)))
      .subscribe(() => {
        this.notifications.add({
          severity: 'success',
          summary: 'Employé supprimé',
          detail: comptes.length ? `Compte détaché : ${comptes.join(', ')}` : undefined,
          life: 5000
        });
        this.open.set(false);
        this.supprime.emit();
      });
  }
}
