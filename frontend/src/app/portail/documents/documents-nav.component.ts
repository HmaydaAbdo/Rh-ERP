import { ChangeDetectionStrategy, Component } from '@angular/core';
import { RouterLink, RouterLinkActive } from '@angular/router';

/** Les documents administratifs, d'une page à l'autre ; le document ouvert est annoncé et mis en gras. */
@Component({
  selector: 'app-documents-nav',
  imports: [RouterLink, RouterLinkActive],
  template: `
    <nav class="app-muted" aria-label="Documents">
      @for (document of documents; track document.route; let dernier = $last) {
        <a [routerLink]="document.route" routerLinkActive="font-semibold" ariaCurrentWhenActive="page" [routerLinkActiveOptions]="{ exact: true }">{{ document.libelle }}</a>
        @if (!dernier) {
          <span aria-hidden="true"> · </span>
        }
      }
    </nav>
  `,
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class DocumentsNavComponent {
  protected readonly documents = [
    { route: '/documents', libelle: 'Attestation de travail' },
    { route: '/documents/certificat', libelle: 'Certificat de travail' },
    { route: '/documents/domiciliation', libelle: 'Domiciliation de salaire' }
  ];
}
