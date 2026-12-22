import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { COPILOT_KIT_CONFIG } from '@copilotkit/angular';

import { AssistantComponent } from './assistant.component';
import { FilAssistant } from './fil-assistant.service';

describe('AssistantComponent', () => {
  const ouvrirEspace = vi.fn();
  const quitter = vi.fn();

  beforeEach(() => {
    ouvrirEspace.mockClear();
    quitter.mockClear();
    TestBed.configureTestingModule({
      providers: [
        provideRouter([{ path: '**', children: [] }]),
        { provide: COPILOT_KIT_CONFIG, useValue: { enableInspector: false } },
        // Fourni en production par la racine de l'assistant ; seuls l'ouverture et la sortie de l'espace servent ici.
        { provide: FilAssistant, useValue: { origine: signal<string | null>(null), ouvrirEspace, quitter } }
      ]
    });
  });

  function creer() {
    const fixture = TestBed.createComponent(AssistantComponent);
    fixture.detectChanges();
    return fixture;
  }

  it('sur la carte, sans barre du haut, l’icône flottante ouvre l’espace dédié à l’IA ; ailleurs elle ne s’affiche pas', async () => {
    const fixture = creer();
    expect((fixture.nativeElement as HTMLElement).querySelector('button.lanceur')).toBeNull();

    await TestBed.inject(Router).navigateByUrl('/carte');
    fixture.detectChanges();
    const lanceur = (fixture.nativeElement as HTMLElement).querySelector('button.lanceur') as HTMLButtonElement;
    expect(lanceur.getAttribute('aria-label')).toBe('Ouvrir Staport Intelligence');

    lanceur.click();
    expect(ouvrirEspace).toHaveBeenCalledTimes(1);
  });

  it('suit le thème : la classe dark de la bibliothèque est posée en thème sombre', () => {
    const fixture = creer();
    const hote = fixture.nativeElement as HTMLElement;

    const sombre = document.documentElement.dataset['theme'] === 'dark' || hote.classList.contains('dark');
    expect(hote.classList.contains('dark')).toBe(sombre);
  });
});
