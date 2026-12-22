import { Combobox, ComboboxPopup, ComboboxWidget } from '@angular/aria/combobox';
import { Listbox, Option } from '@angular/aria/listbox';
import { CdkConnectedOverlay, CdkOverlayOrigin, ConnectedPosition } from '@angular/cdk/overlay';
import { ChangeDetectionStrategy, Component, ElementRef, inject, input, output, signal, viewChild } from '@angular/core';

import { IconComponent } from '../icon/icon.component';

/** Un résultat : où il mène (`lien`), ce qu'il est (`libelle`, `detail`) et son icône. */
export interface ResultatRecherche {
  readonly lien: string;
  readonly libelle: string;
  readonly detail: string;
  readonly icone: string;
}

const POSITIONS: ConnectedPosition[] = [
  { originX: 'start', originY: 'bottom', overlayX: 'start', overlayY: 'top', offsetY: 4 },
  { originX: 'end', originY: 'bottom', overlayX: 'end', overlayY: 'top', offsetY: 4 }
];

/**
 * Champ de recherche de la barre du haut (Angular Aria `combobox` + `listbox`, overlay du CDK) : flèches, Entrée, Échap ; `Alt R`
 * y place le curseur depuis tout écran. Il ne connaît aucun domaine : l'application écoute `terme` et fournit `resultats`.
 */
@Component({
  selector: 'stp-recherche-globale',
  imports: [Combobox, ComboboxPopup, ComboboxWidget, Listbox, Option, CdkConnectedOverlay, CdkOverlayOrigin, IconComponent],
  templateUrl: './recherche-globale.component.html',
  styleUrl: './recherche-globale.component.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { '(document:keydown)': 'raccourci($event)' }
})
export class RechercheGlobaleComponent {
  readonly placeholder = input.required<string>();
  readonly resultats = input<readonly ResultatRecherche[]>([]);
  readonly chargement = input(false);
  /** Message affiché à la place des résultats quand la recherche a échoué. */
  readonly erreur = input<string | null>(null);

  readonly terme = output<string>();
  readonly choisi = output<ResultatRecherche>();

  protected readonly positions = POSITIONS;
  protected readonly saisie = signal('');
  protected readonly ouvert = signal(false);
  protected readonly aucun: ResultatRecherche[] = [];
  private readonly hote = inject<ElementRef<HTMLElement>>(ElementRef);
  private readonly champ = viewChild.required<ElementRef<HTMLInputElement>>('champ');

  protected saisir(texte: string): void {
    this.saisie.set(texte);
    this.ouvert.set(texte.trim() !== '');
    this.terme.emit(texte.trim());
  }

  protected choisir(valeurs: ResultatRecherche[]): void {
    const resultat = valeurs[0];
    if (resultat) {
      this.vider();
      this.choisi.emit(resultat);
    }
  }

  protected clicExterieur(evenement: MouseEvent): void {
    if (!this.hote.nativeElement.contains(evenement.target as Node)) {
      this.ouvert.set(false);
    }
  }

  protected raccourci(evenement: KeyboardEvent): void {
    if (evenement.altKey && !evenement.ctrlKey && !evenement.metaKey && evenement.code === 'KeyR') {
      evenement.preventDefault();
      this.champ().nativeElement.focus();
      this.champ().nativeElement.select();
    }
  }

  private vider(): void {
    this.saisie.set('');
    this.ouvert.set(false);
    this.terme.emit('');
  }
}
