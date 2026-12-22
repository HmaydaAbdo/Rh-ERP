import { computed, inject, Injectable, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { catchError, forkJoin, map, of } from 'rxjs';

import type { FiltreRapide } from '../../../shared/ui/filtres-rapides/filtres-rapides.component';
import { EmployeeDroits } from '../models/employee-droits';
import { EmployeeService } from '../services/employee.service';
import { AUCUN_FILTRE, EmployeeFiltres, memesFiltres, versCriteres } from './employee-filtres';

type Dossier = 'tous' | 'salaire' | 'cnss' | 'rib' | 'sortis';

/** Ce que chaque dossier pose sur les filtres ; « Tous » les retire. */
const DOSSIERS: Record<Dossier, { libelle: string; filtre: Partial<EmployeeFiltres> }> = {
  tous: { libelle: 'Tous', filtre: {} },
  salaire: { libelle: 'Salaire à compléter', filtre: { salaireACompleter: true } },
  cnss: { libelle: 'CNSS à déclarer', filtre: { cnssADeclarer: true } },
  rib: { libelle: 'RIB manquant', filtre: { ribManquant: true } },
  sortis: { libelle: 'Sortis', filtre: { statut: 'INACTIF' } }
};

/** Les filtres sans aucun dossier : ce que l'utilisateur a choisi par ailleurs (chantier, nom…). */
function sansDossier(filtres: EmployeeFiltres): EmployeeFiltres {
  return { ...filtres, salaireACompleter: false, cnssADeclarer: false, ribManquant: false, statut: filtres.statut === 'INACTIF' ? null : filtres.statut };
}

/**
 * Dossiers à traiter des employés (pastilles au-dessus de la liste), avec leur nombre pour les autres filtres posés. Un dossier
 * n'est proposé qu'à qui voit les données qu'il révèle. Fourni par la page : les vues le préviennent (`recharger`) après une action.
 */
@Injectable()
export class EmployeeDossiers {
  private readonly service = inject(EmployeeService);
  private readonly droits = inject(EmployeeDroits);

  readonly filtres = signal<EmployeeFiltres>(AUCUN_FILTRE);

  private readonly proposes = computed<Dossier[]>(() => [
    'tous',
    ...(this.droits.voitRemuneration() ? (['salaire'] as const) : []),
    ...(this.droits.colonnesCnss() ? (['cnss'] as const) : []),
    ...(this.droits.voitBanque() ? (['rib'] as const) : []),
    'sortis'
  ]);
  private readonly base = computed(() => sansDossier(this.filtres()), { equal: memesFiltres });

  private readonly totaux = rxResource({
    params: () => ({ base: this.base(), dossiers: this.proposes() }),
    stream: ({ params }) =>
      forkJoin(
        params.dossiers.map((dossier) =>
          this.service.search(versCriteres({ ...params.base, ...DOSSIERS[dossier].filtre }), { page: 0, size: 1 }).pipe(
            map((page): number | null => page.page.totalElements),
            // Un nombre manquant ne bloque pas la liste : la pastille reste utilisable, sans nombre.
            catchError(() => of(null))
          )
        )
      )
  });

  readonly liste = computed<FiltreRapide[]>(() => {
    const totaux = this.totaux.hasValue() ? this.totaux.value() : [];
    return this.proposes().map((id, i) => ({ id, libelle: DOSSIERS[id].libelle, total: totaux[i] ?? null }));
  });

  /** Le dossier ouvert, ou aucun quand les filtres en combinent plusieurs (lien ou demande à l'assistant). */
  readonly actif = computed<string | null>(() => this.proposes().find((id) => memesFiltres(this.filtres(), { ...this.base(), ...DOSSIERS[id].filtre })) ?? null);

  /** Les filtres après l'ouverture d'un dossier : il remplace le précédent, les autres filtres restent. */
  ouvrir(id: string): EmployeeFiltres {
    return { ...this.base(), ...(id in DOSSIERS ? DOSSIERS[id as Dossier].filtre : {}) };
  }

  recharger(): void {
    this.totaux.reload();
  }
}
