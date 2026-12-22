import { TestBed } from '@angular/core/testing';

import { DensiteService } from './densite.service';

describe('DensiteService', () => {
  beforeEach(() => localStorage.removeItem('staport-densite'));
  afterEach(() => {
    localStorage.removeItem('staport-densite');
    document.documentElement.removeAttribute('data-densite');
  });

  it('est compacte par défaut, puis retient le choix', () => {
    const service = TestBed.inject(DensiteService);
    expect(document.documentElement.getAttribute('data-densite')).toBe('compacte');

    service.basculer();
    expect(document.documentElement.getAttribute('data-densite')).toBe('confortable');

    TestBed.resetTestingModule();
    expect(TestBed.inject(DensiteService).densite()).toBe('confortable');
  });
});
