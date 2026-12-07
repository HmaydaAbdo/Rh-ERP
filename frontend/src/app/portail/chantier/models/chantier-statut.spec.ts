import { Chantier } from './chantier.model';
import { annonceAffectes, confirmationStatutChantier } from './chantier-statut';

describe('confirmation de clôture d’un chantier', () => {
  const chantier = { id: 1, code: 'C168', actif: true } as Chantier;

  it('annonce les employés en poste restés affectés', () => {
    expect(annonceAffectes(0)).toBe('');
    expect(annonceAffectes(1)).toContain('1 employé en poste y est encore affecté');
    expect(confirmationStatutChantier(chantier, 22).message).toContain('22 employés en poste y sont encore affectés');
  });

  it('ne dit rien des employés quand il n’y en a pas', () => {
    expect(confirmationStatutChantier(chantier).message).not.toContain('affecté');
  });
});
