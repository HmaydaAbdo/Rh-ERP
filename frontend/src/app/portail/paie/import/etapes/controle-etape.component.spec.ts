import { titreErreur } from './controle-etape.component';

describe('titre d’une erreur de date d’embauche (KAN-354)', () => {
  it('est le même pour toutes les dates : une seule ligne dans le récapitulatif', () => {
    const titre = (date: string) => titreErreur('dateEmbauche', `la paie de mars 2026 est antérieure à l'embauche du ${date} : corrigez la date`);
    expect([titre('13/04/2026'), titre('01/05/2026')]).toEqual(['Paie antérieure à l’embauche', 'Paie antérieure à l’embauche']);
  });
});
