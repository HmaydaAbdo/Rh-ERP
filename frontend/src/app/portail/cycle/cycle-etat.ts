import { computed, Injectable, inject, signal } from '@angular/core';
import { rxResource, toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router } from '@angular/router';
import { finalize, map } from 'rxjs';

import { NotificationService } from '../../shared/ui/feedback/feedback.service';
import { telechargerFichier } from '../../shared/utils/telecharger-fichier';
import { LigneMouvement, TextesMouvement } from '../mouvement/mouvement-agregats';
import { CycleEmploi, CycleFiltres, lireFiltresCycle, parametresCycle, requeteCycle, situationDe, SITUATIONS } from './cycle.model';
import { CycleService } from './cycle.service';

export const TEXTES_CYCLES: TextesMouvement = {
  portee: '',
  part: 'du total',
  chargement: 'Chargement des périodes…',
  resultats: 'Résultats',
  chiffres: 'Chiffres des périodes',
  affectes: 'où les périodes sont affectées',
  videCartes: 'Aucune période ne correspond à ces critères.',
  videAnalytique: 'Aucune période ne correspond à ces critères.'
};

/**
 * Les périodes d'emploi, chargées une fois par la coque `CycleVuesComponent` et lues par ses trois vues. Les filtres viennent de
 * l'URL : changer d'onglet ne recharge rien, changer un filtre recharge une fois, et l'export reprend les mêmes filtres.
 */
@Injectable()
export class CycleEtat {
  private readonly service = inject(CycleService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly notifications = inject(NotificationService);

  readonly filtres = toSignal(this.route.queryParamMap.pipe(map(lireFiltresCycle)), {
    initialValue: lireFiltresCycle(this.route.snapshot.queryParamMap)
  });
  readonly resultat = rxResource({
    params: () => this.filtres(),
    stream: ({ params }) => this.service.rechercher(requeteCycle(params))
  });
  readonly periodes = computed<CycleEmploi[]>(() => (this.resultat.hasValue() ? this.resultat.value() : []));
  readonly exportEnCours = signal(false);

  /** Les périodes vues comme les lignes des vues Cartes et Analytique : la catégorie est la situation. */
  readonly lignes = computed<LigneMouvement[]>(() =>
    this.periodes().map((periode) => {
      const situation = situationDe(periode);
      return {
        employeId: periode.employeId,
        nomPrenom: periode.nomPrenom,
        categorie: SITUATIONS[situation].libelle,
        categorieCle: situation,
        chantierId: periode.chantierId,
        chantier: periode.chantier,
        equipeId: periode.equipeId,
        equipe: periode.equipe,
        fonctionId: periode.fonctionId,
        fonction: periode.fonction
      };
    })
  );

  appliquer(filtres: CycleFiltres): void {
    void this.router.navigate([], { replaceUrl: true, queryParams: parametresCycle(filtres), queryParamsHandling: 'merge' });
  }

  exporter(): void {
    this.exportEnCours.set(true);
    this.service
      .exporter(requeteCycle(this.filtres()))
      .pipe(finalize(() => this.exportEnCours.set(false)))
      .subscribe({
        next: (fichier) => telechargerFichier(fichier, 'Cycles_emploi.xlsx'),
        error: () => this.notifications.add({ severity: 'error', summary: 'Impossible d’exporter les cycles d’emploi.' })
      });
  }
}
