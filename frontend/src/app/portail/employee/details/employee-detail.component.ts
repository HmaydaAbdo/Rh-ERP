import { DatePipe, DecimalPipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { finalize } from 'rxjs';

import { AuthService } from '../../../core/auth/services/auth.service';
import { ConfirmDialogService, NotificationService } from '../../../shared/ui/feedback/feedback.service';
import { BadgeComponent } from '../../../shared/ui/badge/badge.component';
import { ButtonComponent } from '../../../shared/ui/button/button.directive';
import { MenuAction, MenuButtonComponent } from '../../../shared/ui/menu/menu-button.component';
import { MessageComponent } from '../../../shared/ui/message/message.component';
import { OngletDirective, OngletsComponent } from '../../../shared/ui/onglets/onglets.component';
import { ListesVisitees } from '../../../shared/ui/retour/listes-visitees.service';
import { RetourComponent } from '../../../shared/ui/retour/retour.component';
import { AuditHistoriqueComponent } from '../../audit/historique/audit-historique.component';
import { PaieParcoursComponent } from '../../paie/parcours/paie-parcours.component';
import { EmployeeDroits } from '../models/employee-droits';
import { Employee } from '../models/employee.model';
import { libelleStatutEmploye } from '../models/employee-statut';
import { EmployeeService } from '../services/employee.service';
import { EmployeePeriodesComponent } from '../periodes/employee-periodes.component';
import { naissanceInconnue } from '../models/age-embauche';
import { ribLisible } from '../models/rib';
import { EmployeeCnssRedeclarationComponent } from '../cnss/employee-cnss-redeclaration.component';
import { EmployeeReembaucheComponent } from '../reembauche/employee-reembauche.component';
import { EmployeeSortieComponent } from '../sortie/employee-sortie.component';
import { EmployeeSuppressionComponent } from '../suppression/employee-suppression.component';

/** Années et mois pleins entre deux dates (`aaaa-mm-jj`) et aujourd'hui. */
function duree(depuis: string, aujourdhui: Date): { annees: number; mois: number } {
  const [annee, mois, jour] = depuis.split('-').map(Number);
  let total = (aujourdhui.getFullYear() - annee) * 12 + (aujourdhui.getMonth() + 1 - mois);
  if (aujourdhui.getDate() < jour) {
    total--;
  }
  total = Math.max(0, total);
  return { annees: Math.floor(total / 12), mois: total % 12 };
}

/**
 * Fiche d'un employé : un en-tête stable (identité, état, actions) et des onglets tenus dans l'URL (`?onglet=paie`). Résumé : sa situation actuelle (celle du dernier mois de paie, voir ADR 0010), son ancienneté et
 * son âge ; chaque groupe de champs suit les droits (`EmployeeDroits`) : âge, déclaration CNSS, salaire et parcours de paie
 * (`PaieParcoursComponent`, domaine Paie, qui montre les montants) n'apparaissent qu'à qui peut les voir.
 */
@Component({
  selector: 'app-employee-detail',
  imports: [DatePipe, DecimalPipe, RouterLink, AuditHistoriqueComponent, ButtonComponent, BadgeComponent, MenuButtonComponent, OngletDirective, OngletsComponent, RetourComponent, MessageComponent, PaieParcoursComponent, EmployeePeriodesComponent, EmployeeSortieComponent, EmployeeReembaucheComponent, EmployeeSuppressionComponent, EmployeeCnssRedeclarationComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './employee-detail.component.html'
})
export class EmployeeDetailComponent {
  protected readonly libelleStatut = libelleStatutEmploye;
  private readonly authService = inject(AuthService);
  private readonly droits = inject(EmployeeDroits);

  protected readonly canWrite = this.droits.peutModifier;
  protected readonly peutSortir = this.droits.peutSortir;
  protected readonly sortieOuverte = signal(false);
  protected readonly peutReembaucher = this.droits.peutReembaucher;
  protected readonly reembaucheOuverte = signal(false);
  protected readonly peutSupprimer = computed(() => this.droits.peut('supprimer'));
  protected readonly suppressionOuverte = signal(false);
  private readonly router = inject(Router);

  private readonly listes = inject(ListesVisitees);

  /** La fiche n'existe plus : retour à la liste, telle que l'utilisateur l'a quittée. */
  protected apresSuppression(): void {
    void this.router.navigateByUrl(this.listes.adresse('/employees'));
  }
  protected readonly annulationEnCours = signal(false);
  private readonly confirmation = inject(ConfirmDialogService);
  private readonly notifications = inject(NotificationService);
  protected readonly voitRemuneration = this.droits.voitRemuneration;
  protected readonly voitPersonnel = computed(() => this.droits.lit('PERSONNEL'));
  protected readonly voitCnss = computed(() => this.droits.lit('CNSS'));
  protected readonly voitBanque = computed(() => this.droits.lit('BANQUE'));
  protected readonly ribLisible = ribLisible;
  /** Le parcours vient des bulletins (domaine Paie) et montre les montants : il suit aussi la Rémunération. */
  protected readonly voitParcours = computed(() => this.voitRemuneration() && this.authService.hasPermission('PAIE_READ'));

  protected readonly canViewHistory = computed(() => this.authService.hasPermission('AUDIT_READ'));

  protected readonly peutCompleterSalaire = computed(() => this.canWrite() && this.droits.ecrit('REMUNERATION'));

  /** Actions rares ou destructrices, derrière « Autres actions ». */
  protected readonly autresActions = computed<MenuAction[]>(() => {
    const employe = this.employee();
    return employe === null
      ? []
      : [
          ...(this.peutSortir() && employe.statut === 'INACTIF'
            ? [{ label: 'Rétablir en poste', icon: 'history', disabled: this.annulationEnCours(), command: () => this.annulerSortie(employe) }]
            : []),
          ...(this.peutSupprimer() ? [{ label: 'Supprimer', icon: 'trash-2', danger: true, command: () => this.suppressionOuverte.set(true) }] : [])
        ];
  });

  private readonly route = inject(ActivatedRoute);
  private readonly employeeService = inject(EmployeeService);
  private readonly destroyRef = inject(DestroyRef);

  protected readonly employee = signal<Employee | null>(null);

  protected readonly onglet = signal(this.route.snapshot.queryParamMap.get('onglet'));

  /** L'onglet ouvert est dans l'URL (lien, rechargement), sans créer d'étape dans l'historique du navigateur. */
  protected ouvrirOnglet(id: string | null): void {
    this.onglet.set(id);
    void this.router.navigate([], { relativeTo: this.route, replaceUrl: true, queryParams: { onglet: id }, queryParamsHandling: 'merge' });
  }

  protected declarer(fiche: Employee): void {
    this.employee.set(fiche);
  }

  /** Relit la fiche sans quitter l'onglet ouvert. */
  protected relire(id: number): void {
    this.employeeService.getById(id).pipe(takeUntilDestroyed(this.destroyRef)).subscribe((fiche) => this.employee.set(fiche));
  }
  protected readonly loading = signal(true);
  protected readonly erreurChargement = signal(false);

  protected readonly anciennete = computed(() => {
    const employe = this.employee();
    if (!employe) {
      return '';
    }
    const { annees, mois } = duree(employe.dateEmbauche, new Date());
    const morceaux = [annees > 0 ? `${annees} an${annees > 1 ? 's' : ''}` : '', mois > 0 ? `${mois} mois` : ''].filter(Boolean);
    return morceaux.length > 0 ? morceaux.join(' et ') : 'Moins d’un mois';
  });

  protected readonly naissanceInconnue = computed(() => naissanceInconnue(this.employee()?.dateNaissance));
  protected readonly age = computed(() => {
    const employe = this.employee();
    return employe?.dateNaissance ? duree(employe.dateNaissance, new Date()).annees : 0;
  });

  constructor() {
    this.charger();
  }

  protected charger(): void {
    this.loading.set(true);
    this.erreurChargement.set(false);
    const id = Number(this.route.snapshot.paramMap.get('id'));
    this.employeeService.getById(id).pipe(takeUntilDestroyed(this.destroyRef), finalize(() => this.loading.set(false))).subscribe({
      next: (employee) => this.employee.set(employee),
      error: () => this.erreurChargement.set(true)
    });
  }

  /** Sortie (STC ou Abandon) annulée par négociation ou par erreur : la fiche redevient « En poste », sans réembauche. */
  protected annulerSortie(employe: Employee): void {
    this.confirmation.confirm({
      header: 'Rétablir en poste',
      message: `${employe.nomPrenom} redeviendra « En poste » avec son chantier et son équipe d’avant la sortie, sans réembauche. Son compte de connexion sera réactivé, et son bulletin et ses heures supplémentaires du mois de la sortie repasseront en règle normale (plus de STC). La fin de déclaration CNSS de cette sortie, si elle est saisie, sera effacée.`,
      acceptLabel: 'Rétablir en poste',
      rejectLabel: 'Garder la sortie',
      accept: () => {
        this.annulationEnCours.set(true);
        this.employeeService
          .annulerSortie(employe.id, { version: employe.version })
          .pipe(finalize(() => this.annulationEnCours.set(false)))
          .subscribe((resultat) => {
            this.employee.set(resultat.employe);
            this.notifications.add({ severity: 'success', summary: 'Employé rétabli en poste', life: 4000 });
          });
      }
    });
  }
}
