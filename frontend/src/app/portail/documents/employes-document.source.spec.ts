import { firstValueFrom, of } from 'rxjs';

import { Employee } from '../employee/models/employee.model';
import { EmployeeService } from '../employee/services/employee.service';
import { employesPourDocument } from './employes-document.source';

const EMPLOYE = { id: 9, nomPrenom: 'ALAMI YOUSSEF', cin: 'AB123456' } as Employee;

describe('employesPourDocument', () => {
  it('propose les employés en poste, trouve aussi un sorti par son nom et dit ce qui manque à leur fiche', async () => {
    const search = vi.fn().mockReturnValue(of({ content: [EMPLOYE, { ...EMPLOYE, id: 10 }], page: { totalElements: 2, number: 0, size: 20, totalPages: 1 } }));
    const service = { search, getById: () => of(EMPLOYE) } as unknown as EmployeeService;
    const source = employesPourDocument(service, ({ id }) => (id === 10 ? ['le RIB n’est pas renseigné'] : []));

    const page = await firstValueFrom(source.fetchPage(0, 20, ' alami '));

    expect(search).toHaveBeenCalledWith({ recherche: 'alami' }, { page: 0, size: 20, sort: 'nomPrenom,asc' });
    await firstValueFrom(source.fetchPage(0, 20, ' '));
    expect(search).toHaveBeenLastCalledWith({ statut: 'ACTIF' }, { page: 0, size: 20, sort: 'nomPrenom,asc' });
    expect(page.items.map((e) => e.displayLabel)).toEqual([
      'ALAMI YOUSSEF — AB123456',
      'ALAMI YOUSSEF — AB123456 (impossible : le RIB n’est pas renseigné)'
    ]);
    expect((await firstValueFrom(source.fetchById(9))).displayLabel).toBe('ALAMI YOUSSEF — AB123456');
  });
});
