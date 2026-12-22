import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { HeuresSuppService } from './heures-supp.service';

describe('HeuresSuppService', () => {
  let service: HeuresSuppService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
    service = TestBed.inject(HeuresSuppService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('recherche avec pagination et critères du domaine', () => {
    service.search({ periode: '2026-10', chantierIds: [4], equipeIds: [0], fonctionIds: [8] }, 1, 15).subscribe();
    const request = http.expectOne((req) => req.url === 'heures-supp/search');
    expect(request.request.method).toBe('POST');
    expect(request.request.params.get('page')).toBe('1');
    expect(request.request.params.get('size')).toBe('15');
    expect(request.request.body).toEqual({ periode: '2026-10', chantierIds: [4], equipeIds: [0], fonctionIds: [8] });
    request.flush({ content: [], page: { totalElements: 0 } });
  });

  it('exporte le PDF avec les filtres, la recherche et le tri de la vue', () => {
    service.exporterPdf({ periode: '2026-10', chantierIds: [4], cin: 'AB1', nomPrenom: 'Sal' }, 'montant,desc', 'signature_empreinte').subscribe();
    const request = http.expectOne('heures-supp/export/pdf');
    expect(request.request.method).toBe('POST');
    expect(request.request.responseType).toBe('blob');
    expect(request.request.body).toEqual({ periode: '2026-10', chantierIds: [4], cin: 'AB1', nomPrenom: 'Sal', tri: 'montant,desc', mode: 'signature_empreinte' });
    request.flush(new Blob(['%PDF']));
  });

  it('exporte le tableau Répartition par chantier de l’analytique en Excel et en PDF', () => {
    service.exporterRepartition({ periode: '2026-10', equipeIds: [3] }, 'CHANTIER', 'xlsx').subscribe();
    service.exporterRepartition({ periode: '2026-10' }, 'FONCTION', 'pdf').subscribe();
    const excel = http.expectOne('heures-supp/analytique/export/xlsx');
    const pdf = http.expectOne('heures-supp/analytique/export/pdf');
    expect(excel.request.method).toBe('POST');
    expect(excel.request.responseType).toBe('blob');
    expect(excel.request.body).toEqual({ periode: '2026-10', equipeIds: [3], dimension: 'CHANTIER' });
    expect(pdf.request.body).toEqual({ periode: '2026-10', dimension: 'FONCTION' });
    excel.flush(new Blob(['xlsx']));
    pdf.flush(new Blob(['%PDF']));
  });

  it('charge les forfaits du dernier mois du chantier', () => {
    let recu: unknown;
    service.forfaitsPrecedents('2026-10', 4).subscribe((forfaits) => (recu = forfaits));
    const request = http.expectOne((r) => r.url === 'heures-supp/import/forfaits-precedents');
    expect(request.request.params.get('periode')).toBe('2026-10');
    expect(request.request.params.get('chantierId')).toBe('4');
    request.flush([{ cin: 'AB1', nomPrenom: 'Amal', montantDh: 400, periode: '2026-09' }]);
    expect(recu).toEqual([{ cin: 'AB1', nomPrenom: 'Amal', montantDh: 400, periode: '2026-09' }]);
  });

  it('crée, modifie et supprime les lignes avec leurs contrats dédiés', () => {
    service.creer({ employeeId: 7, periode: '2026-10', chantierId: 4, heuresSupplementaires: 2, forfaitDh: null }).subscribe();
    const creation = http.expectOne('heures-supp');
    expect(creation.request.method).toBe('POST');
    expect(creation.request.body).toEqual({ employeeId: 7, periode: '2026-10', chantierId: 4, heuresSupplementaires: 2, forfaitDh: null });
    creation.flush({ id: 1 });

    service.modifier(1, { version: 0, heuresSupplementaires: 3, forfaitDh: null }).subscribe();
    const modification = http.expectOne('heures-supp/1');
    expect(modification.request.method).toBe('PUT');
    expect(modification.request.body).toEqual({ version: 0, heuresSupplementaires: 3, forfaitDh: null });
    modification.flush({ id: 1 });

    service.supprimer(1).subscribe();
    const suppression = http.expectOne('heures-supp/1');
    expect(suppression.request.method).toBe('DELETE');
    suppression.flush(null);

    service.supprimerMois('2026-10', 8).subscribe();
    const purge = http.expectOne('heures-supp/suppression-mois');
    expect(purge.request.method).toBe('POST');
    expect(purge.request.body).toEqual({ periode: '2026-10', nombreAttendu: 8 });
    purge.flush(8);
  });

  it('charge les périodes et les agrégats analytiques', () => {
    service.periodes().subscribe();
    http.expectOne('heures-supp/periodes').flush(['2026-10']);
    service.analyser({ periode: '2026-10', chantierIds: [4] }).subscribe();
    const request = http.expectOne('heures-supp/analytique');
    expect(request.request.body).toEqual({ periode: '2026-10', chantierIds: [4] });
    request.flush({ periode: '2026-10' });
  });

  it('transmet le fichier, le périmètre et les forfaits au wizard', () => {
    const file = new File(['xlsx'], 'heures.xlsx');
    const forfaits = [{ cin: 'AB123', montantDh: 500 }];
    service.verifierPrerequis('2026-10', 4).subscribe();
    const prerequis = http.expectOne((req) => req.url.endsWith('/import/prerequis'));
    expect(prerequis.request.params.get('chantierId')).toBe('4');
    prerequis.flush({ pret: true });

    service.analyserImport(file, '2026-10', 4, forfaits).subscribe();
    const analyse = http.expectOne((req) => req.url.endsWith('/import/analyse'));
    expect(analyse.request.method).toBe('POST');
    expect(analyse.request.params.get('periode')).toBe('2026-10');
    expect(analyse.request.body.get('file')).toBe(file);
    expect(analyse.request.body.get('forfaits')).toBe(JSON.stringify({ forfaits }));
    analyse.flush({ pret: true });
  });

  it('télécharge le modèle Excel attendu par le wizard', () => {
    service.telechargerModele().subscribe();
    const request = http.expectOne('heures-supp/import/modele');
    expect(request.request.method).toBe('GET');
    expect(request.request.responseType).toBe('blob');
    request.flush(new Blob(['modele']));
  });

  it('envoie les corrections explicites puis l’import, sans route de remplacement', () => {
    const file = new File(['xlsx'], 'heures.xlsx');
    service.corrigerImport(file, '2026-10', 4, { aligner: [{ employeId: 7 }], creer: [] }).subscribe();
    const corrections = http.expectOne((req) => req.url.endsWith('/import/corrections'));
    expect(typeof corrections.request.body.get('corrections')).toBe('string');
    corrections.flush({ pret: true });

    service.importer(file, '2026-10', 4).subscribe();
    http.expectOne((req) => req.url === 'heures-supp/import').flush({ lignesHeures: 1 });

    const autresChantiers = { ajouter: ['AB123'], ecarter: ['CD456'] };
    service.importer(file, '2026-10', 4, [], false, autresChantiers).subscribe();
    const avecReponses = http.expectOne((req) => req.url === 'heures-supp/import');
    expect(avecReponses.request.body.get('autresChantiers')).toBe(JSON.stringify(autresChantiers));
    avecReponses.flush({ lignesHeures: 1 });
    expect('remplacer' in service).toBe(false);
  });
});
