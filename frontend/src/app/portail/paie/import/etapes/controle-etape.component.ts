import { DecimalPipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';

import { TableColumn } from '../../../../shared/table/table-columns';
import { TableCellDirective, TableComponent } from '../../../../shared/ui/table/table.component';
import { ButtonComponent } from '../../../../shared/ui/button/button.directive';
import { DateInputComponent } from '../../../../shared/ui/date-input/date-input.component';
import { IconComponent } from '../../../../shared/ui/icon/icon.component';
import { MessageComponent } from '../../../../shared/ui/message/message.component';
import { DoublonCinComponent } from '../../../employee/doublon/doublon-cin.component';
import { PaieImportChamp, PaieImportEcart, PaieImportErreur } from '../../models/paie.model';
import { libellePeriodes } from '../../paie-format';
import { sousCategoriesAvertissements } from '../paie-import-categories';
import { fichierChoisi, PaieImportStore } from '../paie-import.store';

const LIBELLES_CHAMPS: Record<PaieImportChamp, string> = {
  nomPrenom: 'Nom',
  fonction: 'Fonction',
  chantier: 'Chantier',
  equipe: 'Équipe',
  salaire: 'Salaire'
};

/** Nom de la colonne du fichier, par champ en cause ; un champ inconnu s'affiche tel quel. */
const LIBELLES_COLONNES: Record<string, string> = {
  nomPrenom: 'Nom',
  cin: 'CIN',
  fonction: 'Fonction',
  chantier: 'Chantier',
  equipe: 'Équipe',
  observation: 'Observation',
  nombreJoursTravailles: 'Jours travaillés',
  joursRecuperationOuvrable: 'J.R.O',
  joursRecuperationDimanche: 'J.R.D',
  salaireMensuel: 'Salaire',
  primeRoulageOrdinaire: 'Prime RO',
  primeRoulageDimanche: 'Prime RD',
  salaireTotal: 'Total',
  autre: 'Autre'
};

/** Le problème, dit exactement : « Chantier clôturé », « Chantier introuvable », « Fonction introuvable »… */
export function titreErreur(champ: string | null | undefined, raison: string): string {
  // Le motif porte la date de chaque personne : sans titre commun, il y aurait un groupe par date.
  if (champ === 'dateEmbauche') return 'Paie antérieure à l’embauche';
  const colonne = LIBELLES_COLONNES[champ ?? 'autre'] ?? champ ?? 'Autre';
  const motif = raison.split(' : ')[0];
  const texte = motif.toLowerCase().includes(colonne.toLowerCase()) ? motif : `${colonne} : ${motif}`;
  return texte.charAt(0).toUpperCase() + texte.slice(1);
}

/** Au-delà de ce nombre, les erreurs du fichier se regroupent par type, détail à l'ouverture. */
const SEUIL_GROUPES = 8;

export interface GroupeErreurs {
  cle: string;
  libelle: string;
  erreurs: PaieImportErreur[];
  exemple: PaieImportErreur;
  /** Valeurs reçues distinctes (au plus 5), pour repérer d'un coup d'œil les codes en cause. */
  valeurs: string[];
}

/**
 * Étape « Contrôle » de l'assistant d'import (voir `PaieImportWizardComponent`) : chaque problème est rangé avec la façon de
 * le régler — erreurs à corriger dans le fichier (qu'on réimporte d'ici), chantiers clôturés à rouvrir, CIN sans fiche à créer, fiches différentes du
 * fichier à mettre à jour. L'état et les appels sont dans `PaieImportStore`.
 */
@Component({
  selector: 'app-paie-import-etape-controle',
  imports: [TableComponent, TableCellDirective, DecimalPipe, ButtonComponent, DateInputComponent, IconComponent, MessageComponent, DoublonCinComponent],
  templateUrl: './controle-etape.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class PaieImportEtapeControleComponent {
  protected readonly colonnesErreurs: TableColumn[] = [
    { field: 'numeroLigne', header: 'Ligne' },
    { field: 'cin', header: 'CIN' },
    { field: 'nomPrenom', header: 'Nom' },
    { field: 'champ', header: 'Champ' },
    { field: 'valeur', header: 'Valeur reçue' },
    { field: 'raison', header: 'Problème' }
  ];
  protected readonly store = inject(PaieImportStore);
  protected readonly libellesChamps = LIBELLES_CHAMPS;
  protected readonly libelleMois = libellePeriodes;
  protected readonly seuilGroupes = SEUIL_GROUPES;
  private readonly groupesOuverts = signal<string[]>([]);
  /** La liste complète des lignes de la sous-étape est dépliée. */
  protected readonly listeOuverte = signal(false);

  /** Les points à confirmer rangés par motif (équipe vide, salaire différent, salaire nul). */
  protected readonly sousAvertissements = computed(() => sousCategoriesAvertissements(this.store.analyse()?.avertissements ?? []));

  /** Numéro du cas affiché : les cas réglés ont disparu de la liste, donc total plus haut moins restants plus un. */
  protected position(cle: string, restants: number): number {
    return Math.max(1, (this.store.totauxCas()[cle] ?? restants) - restants + 1);
  }

  protected idsEcarts(ecarts: PaieImportEcart[]): number[] {
    return ecarts.map((e) => e.employeId);
  }

  /** Une ligne pour la liste : « Chantier C168 → C057 · Équipe — → TER ». */
  protected resume(ecart: PaieImportEcart): string {
    return ecart.champs
      .map((c) => `${LIBELLES_CHAMPS[c.champ]} ${this.valeur(c.champ, c.base)} → ${this.valeur(c.champ, c.fichier)}`)
      .join(' · ');
  }

  /** Les erreurs du fichier par type (champ en cause), du plus fréquent au moins fréquent. */
  protected readonly groupesErreurs = computed<GroupeErreurs[]>(() => {
    const groupes = new Map<string, PaieImportErreur[]>();
    for (const erreur of this.store.analyse()?.erreurs ?? []) {
      const cle = titreErreur(erreur.champ, erreur.raison);
      groupes.set(cle, [...(groupes.get(cle) ?? []), erreur]);
    }
    return [...groupes.entries()]
      .map(([cle, erreurs]) => ({
        cle,
        libelle: cle,
        erreurs,
        exemple: erreurs[0],
        valeurs: [...new Set(erreurs.map((e) => e.valeur).filter((v): v is string => !!v))].slice(0, 5)
      }))
      .sort((a, b) => b.erreurs.length - a.erreurs.length);
  });

  protected readonly avertissementsRegles = computed(
    () => this.store.categories().find((c) => c.cle === 'avertissements')?.nombre === 0
  );

  protected groupeOuvert(cle: string): boolean {
    return this.groupesOuverts().includes(cle);
  }

  protected basculerGroupe(cle: string): void {
    this.groupesOuverts.update((ouverts) => (ouverts.includes(cle) ? ouverts.filter((c) => c !== cle) : [...ouverts, cle]));
  }

  protected surFichier(evenement: Event): void {
    const fichier = fichierChoisi(evenement);
    if (fichier) {
      this.store.analyser(fichier);
    }
  }

  /** Un écart de salaire se lit en montant ; les autres champs tels quels ; une valeur absente s'écrit « — ». */
  protected valeur(champ: PaieImportChamp, valeur: string | null): string {
    if (valeur === null || valeur === '') {
      return '—';
    }
    return champ === 'salaire' ? Number(valeur).toLocaleString('fr-FR', { maximumFractionDigits: 0 }) : valeur;
  }

  protected salaireChange(champs: { champ: PaieImportChamp }[]): boolean {
    return champs.some((c) => c.champ === 'salaire');
  }

  protected confirmerZero(evenement: Event): void {
    this.store.confirmerSalaireZero.set((evenement.target as HTMLInputElement).checked);
  }

  protected confirmerPeriode(evenement: Event): void {
    this.store.confirmerPeriode((evenement.target as HTMLInputElement).checked);
  }
}
