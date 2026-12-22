import { ChangeDetectionStrategy, Component, computed, inject, input, output, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { finalize } from 'rxjs';

import { NotificationService } from '../../../shared/ui/feedback/feedback.service';
import { ButtonComponent } from '../../../shared/ui/button/button.directive';
import { DialogComponent } from '../../../shared/ui/dialog/dialog.component';
import { MenuAction, MenuButtonComponent } from '../../../shared/ui/menu/menu-button.component';
import { MonthPickerComponent } from '../../../shared/ui/month-picker/month-picker.component';
import { telechargerFichier } from '../../../shared/utils/telecharger-fichier';
import { DernierMoisService } from '../../mouvement/dernier-mois.service';
import { moisCourant, versRequete } from '../../mouvement/mouvement-filtres';
import { AUCUN_FILTRE, EmployeeFiltres, versCriteres } from '../filtres/employee-filtres';
import { EmployeeImportWizardComponent } from '../import/employee-import-wizard.component';
import { EmployeeDroits } from '../models/employee-droits';
import { EmployeeService } from '../services/employee.service';

/**
 * Les actions des employés — Exporter, Importer et Nouvel employé — posées une seule fois dans l'en-tête de la page (voir
 * `EmployeeVuesComponent`). Chaque bouton et chaque entrée de menu n'apparaît qu'avec sa permission. « Exporter » regroupe
 * dans un menu les fichiers à télécharger (liste des employés, Mouvements du mois, CNSS à déclarer quand ce filtre est posé). « Importer »
 * est le seul point d'entrée des imports (Employés, Déclarations CNSS, Statuts de sortie) : il ouvre l'assistant (KAN-331). Un import prévient la page par
 * `importe`, qui recharge la vue.
 */
@Component({
  selector: 'app-employee-actions',
  imports: [RouterLink, ButtonComponent, MenuButtonComponent, DialogComponent, MonthPickerComponent, EmployeeImportWizardComponent],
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
  protected readonly canSortir = this.droits.peutSortir;

  /** Les entrées du menu « Exporter » : la liste CNSS n'y est que si son filtre est posé. */
  protected readonly exports = computed<MenuAction[]>(() => {
    if (!this.canExport()) {
      return [];
    }
    return [
      ...(this.droits.peut('consulter') ? [{ label: 'Liste des employés (Excel)', icon: 'file-spreadsheet', command: () => this.telechargerListe() } satisfies MenuAction] : []),
      { label: 'Mouvements du mois (PDF)', icon: 'file-text', command: () => this.ouvrirMouvements() },
      ...(this.voitCnss() && this.filtres().cnssADeclarer
        ? [{ label: 'CNSS à déclarer (Excel)', icon: 'file-spreadsheet', command: () => this.telechargerCnss() }]
        : [])
    ];
  });

  protected readonly assistantImport = signal(false);
  protected readonly peutOuvrirImport = computed(() => this.canImport() || this.canImportCnss() || this.canSortir());
  protected readonly actionsTelephone = computed<MenuAction[]>(() => [
    ...this.exports(),
    ...(this.peutOuvrirImport() ? [{ label: 'Importer', icon: 'upload', command: () => this.assistantImport.set(true) }] : [])
  ]);
  protected readonly voitCnss = this.droits.voitCnss;
  protected readonly excelEnCours = signal(false);

  protected readonly dialogueMouvements = signal(false);
  protected readonly moisMouvements = signal(moisCourant());
  protected readonly mouvementsEnCours = signal(false);

  /** La liste affichée, avec ses filtres : toutes les pages, et les seules colonnes que l'utilisateur peut lire. */
  protected telechargerListe(): void {
    this.excelEnCours.set(true);
    this.employeeService
      .exporterListe(versCriteres(this.filtres()))
      .pipe(finalize(() => this.excelEnCours.set(false)))
      .subscribe({
        next: (fichier) => telechargerFichier(fichier, 'Employes.xlsx'),
        error: () => this.messageService.add({ severity: 'error', summary: 'Impossible de générer la liste.' })
      });
  }

  protected telechargerCnss(): void {
    this.excelEnCours.set(true);
    this.employeeService
      .exporterCnssADeclarer(versCriteres(this.filtres()))
      .pipe(finalize(() => this.excelEnCours.set(false)))
      .subscribe({
        next: (fichier) => telechargerFichier(fichier, 'CNSS_a_declarer.xlsx'),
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
