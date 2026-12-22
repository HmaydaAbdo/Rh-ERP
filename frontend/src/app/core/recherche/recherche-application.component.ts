import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { Router } from '@angular/router';
import { forkJoin, map, of, switchMap, timer } from 'rxjs';

import { ChantierService } from '../../portail/chantier/services/chantier.service';
import { EmployeeService } from '../../portail/employee/services/employee.service';
import { normaliser } from '../../shared/text/recherche';
import { RechercheGlobaleComponent, ResultatRecherche } from '../../shared/ui/recherche-globale/recherche-globale.component';
import { AuthService } from '../auth/services/auth.service';
import { SIDEBAR_ITEMS } from '../navigation/nav-items';

const DELAI_MS = 250;
const LONGUEUR_MINIMALE = 2;

/**
 * Recherche de la barre du haut : les écrans du menu, les employés (nom ou CIN) et les chantiers (code ou désignation) que
 * l'utilisateur a le droit de consulter. Le serveur applique ses droits à chaque recherche ; un domaine sans droit n'est pas appelé.
 */
@Component({
  selector: 'app-recherche',
  imports: [RechercheGlobaleComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <stp-recherche-globale
      [placeholder]="invite"
      [resultats]="resultats()"
      [chargement]="fiches.isLoading()"
      [erreur]="fiches.error() ? 'Recherche indisponible. Réessayez dans un instant.' : null"
      (terme)="terme.set($event)"
      (choisi)="ouvrir($event)"
    />
  `
})
export class RechercheApplicationComponent {
  private readonly auth = inject(AuthService);
  private readonly employes = inject(EmployeeService);
  private readonly chantiers = inject(ChantierService);
  private readonly router = inject(Router);

  private readonly voitEmployes = this.auth.hasPermission('EMPLOYEE_READ');
  private readonly voitChantiers = this.auth.hasPermission('CHANTIER_READ');
  protected readonly invite = this.voitEmployes
    ? this.voitChantiers ? 'Chercher un employé, un chantier…' : 'Chercher un employé…'
    : this.voitChantiers ? 'Chercher un chantier…' : 'Chercher un écran…';

  protected readonly terme = signal('');

  private readonly ecrans = computed<ResultatRecherche[]>(() => {
    const terme = normaliser(this.terme());
    return terme === ''
      ? []
      : SIDEBAR_ITEMS.filter((item) => this.auth.hasPermission(item.permission) && normaliser(item.label).includes(terme))
          .slice(0, 4)
          .map((item) => ({ lien: item.route, libelle: item.label, detail: 'Écran', icone: item.icon }));
  });

  protected readonly fiches = rxResource({
    params: () => (this.terme().length >= LONGUEUR_MINIMALE && (this.voitEmployes || this.voitChantiers) ? this.terme() : undefined),
    stream: ({ params: terme }) =>
      timer(DELAI_MS).pipe(
        switchMap(() => forkJoin([this.voitEmployes ? this.chercherEmployes(terme) : of([]), this.voitChantiers ? this.chercherChantiers(terme) : of([])])),
        map(([employes, chantiers]) => [...employes, ...chantiers])
      )
  });

  protected readonly resultats = computed(() => [...this.ecrans(), ...(this.fiches.hasValue() ? this.fiches.value() : [])]);

  protected ouvrir(resultat: ResultatRecherche): void {
    void this.router.navigateByUrl(resultat.lien);
  }

  /** Un terme avec un chiffre est un CIN ; sinon c'est un nom. Le résultat ne montre jamais le CIN. */
  private chercherEmployes(terme: string) {
    return this.employes.search(/\d/.test(terme) ? { cin: terme } : { nomPrenom: terme }, { page: 0, size: 6, sort: 'nomPrenom,asc' }).pipe(
      map((page) =>
        page.content.map((e): ResultatRecherche => ({
          lien: `/employees/${e.id}`,
          libelle: e.nomPrenom,
          detail: [e.fonction.abreviation, e.chantier?.code].filter(Boolean).join(' · '),
          icone: 'users'
        }))
      )
    );
  }

  private chercherChantiers(terme: string) {
    return this.chantiers.search(/\d/.test(terme) ? { code: terme } : { designation: terme }, { page: 0, size: 4, sort: 'code,asc' }).pipe(
      map((page) => page.content.map((c): ResultatRecherche => ({ lien: `/chantiers/${c.id}`, libelle: c.nom ?? c.designation, detail: c.code, icone: 'building' })))
    );
  }
}
