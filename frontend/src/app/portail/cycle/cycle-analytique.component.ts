import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';

import { MouvementAnalytiqueComponent } from '../mouvement/analytique/mouvement-analytique.component';
import { formaterAnciennete } from '../sortie/list/sortie-list.component';
import { CycleEtat, TEXTES_CYCLES } from './cycle-etat';
import { CycleEmploi, situationDe } from './cycle.model';

/** Les indicateurs propres aux périodes : employés, réembauchés et durée moyenne des périodes terminées. */
export function chiffresCycles(periodes: readonly CycleEmploi[]) {
  const employes = new Set(periodes.map((p) => p.employeId)).size;
  const reembauches = new Set(periodes.filter((p) => p.nombrePeriodes > 1).map((p) => p.employeId)).size;
  const durees = periodes.filter((p) => situationDe(p) === 'TERMINEE').flatMap((p) => (p.dureeMois === null ? [] : [p.dureeMois]));
  const moyenne = durees.length > 0 ? Math.round(durees.reduce((a, b) => a + b, 0) / durees.length) : null;
  return [
    { libelle: 'Employés concernés', valeur: employes, detail: 'au moins une période affichée' },
    { libelle: 'Réembauchés', valeur: reembauches, detail: 'partis puis revenus' },
    { libelle: 'Durée moyenne', valeur: moyenne === null ? '—' : formaterAnciennete(moyenne), detail: `sur ${durees.length} ${durees.length > 1 ? 'périodes terminées' : 'période terminée'}` }
  ];
}

/** Vue Analytique des cycles d'emploi : les chiffres, puis la répartition des périodes par chantier, équipe et fonction, par situation. */
@Component({
  selector: 'app-cycle-analytique',
  imports: [MouvementAnalytiqueComponent],
  template: `<app-mouvement-analytique
    [lignes]="etat.lignes()"
    [chargement]="etat.resultat.isLoading()"
    [textes]="textes"
    [chiffresSupplementaires]="chiffres()"
    libelleUnite="Périodes"
    libelleCategorie="Situation"
  />`,
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class CycleAnalytiqueComponent {
  protected readonly etat = inject(CycleEtat);
  protected readonly textes = TEXTES_CYCLES;
  protected readonly chiffres = computed(() => chiffresCycles(this.etat.periodes()));
}
