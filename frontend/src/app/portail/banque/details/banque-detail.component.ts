import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';

import { AuthService } from '../../../core/auth/services/auth.service';
import { ButtonComponent } from '../../../shared/ui/button/button.directive';
import { IconComponent } from '../../../shared/ui/icon/icon.component';
import { Banque } from '../models/banque.model';
import { BanqueService } from '../services/banque.service';

@Component({
  selector: 'app-banque-detail',
  imports: [RouterLink, ButtonComponent, IconComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './banque-detail.component.html'
})
export class BanqueDetailComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly banqueService = inject(BanqueService);
  private readonly authService = inject(AuthService);

  protected readonly canWrite = computed(() => this.authService.hasPermission('BANQUE_WRITE'));
  protected readonly canVoirEmployes = computed(() => this.authService.hasPermission('EMPLOYEE_BANQUE_READ'));
  protected readonly banque = signal<Banque | null>(null);

  constructor() {
    const id = Number(this.route.snapshot.paramMap.get('id'));
    this.banqueService.getById(id).subscribe((banque) => this.banque.set(banque));
  }

  protected libelleGenre(banque: Banque): string {
    return banque.genreDirecteur === 'MONSIEUR' ? 'Monsieur (un directeur)' : banque.genreDirecteur === 'MADAME' ? 'Madame (une directrice)' : 'Non précisé';
  }
}
