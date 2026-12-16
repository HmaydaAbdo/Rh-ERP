import { convertToParamMap } from '@angular/router';

import { AUCUN_FILTRE, EmployeeFiltres, lireFiltres, versCriteres, versParametres } from './employee-filtres';

describe('filtres des employés (URL)', () => {
  it("lit tous les filtres d'une URL", () => {
    const filtres = lireFiltres(convertToParamMap({ nom: 'ali', cin: 'AB1', fonctionIds: '7', chantierIds: '3,4', carte: 'oui', equipeIds: '2', statut: 'INACTIF' }));

    expect(filtres).toEqual({ nomPrenom: 'ali', cin: 'AB1', fonctionIds: [7], chantierIds: [3, 4], surCarte: true, equipeIds: [2], statut: 'INACTIF', salaireACompleter: false, cnssADeclarer: false, banqueIds: [], ribManquant: false });
  });

  it('ignore les valeurs invalides', () => {
    const filtres = lireFiltres(convertToParamMap({ chantierIds: 'x,-2,1.5,0', fonctionIds: '', equipeIds: '-1', statut: 'SUSPENDU' }));

    expect(filtres).toEqual({ ...AUCUN_FILTRE, chantierIds: [0] });
  });

  it('garde zéro pour le chantier et l’équipe : sans affectation courante', () => {
    const filtres = lireFiltres(convertToParamMap({ chantierIds: '0', equipeIds: '0, 2' }));

    expect(filtres.chantierIds).toEqual([0]);
    expect(filtres.equipeIds).toEqual([0, 2]);
  });

  it("écrit des paramètres vides à null pour les retirer de l'URL", () => {
    expect(versParametres(AUCUN_FILTRE)).toEqual({ nom: null, cin: null, fonctionIds: null, chantierIds: null, carte: null, equipeIds: null, statut: null, salaire: null, cnss: null, banqueIds: null, rib: null });
  });

  it("relit ce qu'il a écrit", () => {
    const filtres: EmployeeFiltres = { nomPrenom: 'ali', cin: 'AB1', fonctionIds: [7], chantierIds: [3, 4], surCarte: false, equipeIds: [0, 5], statut: 'ACTIF', salaireACompleter: true, cnssADeclarer: false, banqueIds: [2], ribManquant: true };

    const params = Object.fromEntries(Object.entries(versParametres(filtres)).filter(([, valeur]) => valeur !== null));

    expect(lireFiltres(convertToParamMap(params))).toEqual(filtres);
  });

  it("transmet à l'API undefined pour un filtre absent et retire les espaces autour du texte", () => {
    const criteres = versCriteres({ ...AUCUN_FILTRE, nomPrenom: ' ali ', chantierIds: [3], equipeIds: [0] });

    expect(criteres).toEqual({ nomPrenom: 'ali', cin: undefined, fonctionIds: undefined, chantierIds: [3], equipeIds: [0], statut: undefined });
  });
});
