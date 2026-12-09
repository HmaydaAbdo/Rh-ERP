import { ChangeDetectionStrategy, Component, computed, inject, input, output, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { finalize } from 'rxjs';

import { NotificationService } from '../../../shared/ui/feedback/feedback.service';
import { ButtonComponent } from '../../../shared/ui/button/button.directive';
import { DialogComponent } from '../../../shared/ui/dialog/dialog.component';
import { MonthPickerComponent } from '../../../shared/ui/month-picker/month-picker.component';
import { telechargerFichier } from '../../../shared/utils/telecharger-fichier';
import { DernierMoisService } from '../../mouvement/dernier-mois.service';
import { moisCourant, versRequete } from '../../mouvement/mouvement-filtres';
import { AUCUN_FILTRE, EmployeeFiltres, versCriteres } from '../filtres/employee-filtres';
import { EmployeeImportWizardComponent } from '../import/employee-import-wizard.component';
import { EmployeeDroits } from '../models/employee-droits';
import { EmployeeService } from '../services/employee.service';

/**
 * Les actions des employés — Mouvements du mois, Importer et Nouvel employé — posées une seule fois dans l'en-tête de la
 * page (voir `EmployeeVuesComponent`). Chaque bouton n'apparaît qu'avec sa permission. « Importer » est le seul point
 * d'entrée des imports (Employés, Déclarations CNSS) : il ouvre l'assistant (KAN-331). Un import prévient la page par
 * `importe`, qui recharge la vue.
 */
@Component({
  selector: 'app-employee-actions',
  imports: [RouterLink, ButtonComponent, DialogComponent, MonthPickerComponent, EmployeeImportWizardComponent],
  templateUrl: './employee-actions.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class EmployeeActionsComponent {
  /** Des employés ont été importés : la vue affichée doit se recharger. */
  readonly importe = output<void>();
  /** Les filtres de la page : le PDF des mouvements couvre le même périmètre que la liste affichée. */
  readonly filtres = input<EmployeeFiltres>(AUCUN_FILTRE);

  private readonly employeeService = inject(EmployeeService);
  private readonly messageService = inject(NotificationService);
  private readonly dernierMois = inject(DernierMoisService);

  // Chaque action suit sa permission et les groupes qu'elle écrit (`EmployeeDroits`) : sans la Rémunération, créer et
  // importer restent possibles, les fiches naissent « Salaire à compléter ».
  private readonly droits = inject(EmployeeDroits);
  protected readonly canWrite = this.droits.peutCreer;
  protected readonly canImport = this.droits.peutImporter;
  protected readonly canImportCnss = this.droits.peutImporterCnss;
  protected readonly canExport = computed(() => this.droits.peut('exporter'));

  protected readonly assistantImport = signal(false);
  protected readonly voitCnss = this.droits.voitCnss;
  protected readonly cnssEnCours = signal(false);

  protected readonly dialogueMouvements = signal(false);
  protected readonly moisMouvements = signal(moisCourant());
  protected readonly mouvementsEnCours = signal(false);

  protected telechargerCnss(): void {
    this.cnssEnCours.set(true);
    this.employeeService
      .exporterCnssARedeclarer(versCriteres(this.filtres()))
      .pipe(finalize(() => this.cnssEnCours.set(false)))
      .subscribe({
        next: (fichier) => telechargerFichier(fichier, 'CNSS_a_redeclarer.xlsx'),
        error: () => this.messageService.add({ severity: 'error', summary: 'Impossible de générer la liste.' })
      });
  }

  protected ouvrirMouvements(): void {
    this.dialogueMouvements.set(true);
    this.dernierMois.dernierMois().subscribe((mois) => this.moisMouvements.set(mois));
  }

  /** Télécharge le PDF des entrées et sorties du mois choisi, pour les filtres de la page (le statut ne filtre pas ici). */
  protected telechargerMouvements(): void {
    const periode = this.moisMouvements();
    const requete = versRequete({ periode, employes: { ...this.filtres(), statut: null }, valeurs: [] }, 'motifs');
    this.mouvementsEnCours.set(true);
    this.employeeService
      .exporterMouvementsPdf(requete)
      .pipe(finalize(() => this.mouvementsEnCours.set(false)))
      .subscribe({
        next: (pdf) => {
          telechargerFichier(pdf, `Mouvements_${periode}.pdf`);
          this.dialogueMouvements.set(false);
        },
        error: () => this.messageService.add({ severity: 'error', summary: 'Impossible de générer le PDF des mouvements.' })
      });
  }
}
