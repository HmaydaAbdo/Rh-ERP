"""Fonctions en double par faute de frappe, garde-fous d'espaces validés (contrôle des doublons du 2026-11-30).

Le contrôle des doublons, module par module, sur la copie de production du 30/11/2026 n'a trouvé que deux vrais
doublons, tous deux dans les fonctions. La paie a écrit le même poste de deux façons :
- « OP. AOUTOBETONNIERE » pour « OP. AUTOBETONNIERE » ;
- « THECNICIEN DE QUALITÉ » pour « TECHNICIEN DE QUALITE ».
Les homonymes (même nom, autre CIN, autres dates de naissance et d'embauche) sont des personnes distinctes, et les
chantiers suffixés (C085, C085A, C085B) des lots distincts : rien n'y est touché.

La révision, dans une seule transaction et par libellé (jamais par identifiant, propre à chaque environnement) :
1. rattache à la fonction bien orthographiée les employés, bulletins et heures supplémentaires de la fonction mal
   orthographiée, puis supprime cette dernière ; si la bonne n'existe pas, la mauvaise est simplement renommée ;
2. valide les huit contraintes « sans espaces extérieurs » restées NOT VALID depuis la base d'origine : les données les
   respectent toutes. Une contrainte encore enfreinte sur un autre environnement reste NOT VALID, avec un avertissement,
   au lieu de bloquer le démarrage.

Chaque ligne modifiée ou supprimée a sa ligne `_aud` dans une révision MIGRATION, avec son entrée de journal (gabarit
de `conventions/database.md`). Idempotente : sans fonction mal orthographiée, elle n'écrit rien dans l'audit.

Revision ID: 0015_fonctions_fautes_frappe
Revises: 0014_parametre_capital_social
"""

from alembic import op

revision = "0015_fonctions_fautes_frappe"
down_revision = "0014_parametre_capital_social"
branch_labels = None
depends_on = None

# Copie dans `<table>_aud` l'état courant d'une ligne (avant une suppression, après une modification).
AUDITER = """
CREATE FUNCTION pg_temp.auditer(p_table TEXT, p_id BIGINT, p_rev BIGINT, p_type INTEGER) RETURNS VOID AS $f$
DECLARE
    v_colonnes TEXT;
BEGIN
    SELECT string_agg(quote_ident(column_name), ', ' ORDER BY ordinal_position) INTO v_colonnes
      FROM information_schema.columns
     WHERE table_schema = 'public' AND table_name = p_table || '_aud' AND column_name NOT IN ('id', 'rev', 'revtype');
    EXECUTE format('INSERT INTO %I (id, rev, revtype, %s) SELECT id, $1, $2, %s FROM %I WHERE id = $3',
                   p_table || '_aud', v_colonnes, v_colonnes, p_table)
      USING p_rev, p_type, p_id;
END
$f$ LANGUAGE plpgsql;
"""

CORRIGER = r"""
DO $$
DECLARE
    v_rev       BIGINT;
    v_request   TEXT := gen_random_uuid()::text;
    v_c         RECORD;
    v_l         RECORD;
    v_mauvaise  BIGINT;
    v_bonne     BIGINT;
    v_fusions   JSONB := '[]'::jsonb;
    v_renommees JSONB := '[]'::jsonb;
BEGIN
    CREATE TEMPORARY TABLE correction_fonction (mauvais TEXT, bon TEXT) ON COMMIT DROP;
    INSERT INTO correction_fonction VALUES
        ('OP. AOUTOBETONNIERE', 'OP. AUTOBETONNIERE'),
        ('THECNICIEN DE QUALITÉ', 'TECHNICIEN DE QUALITE');

    IF NOT EXISTS (SELECT 1 FROM fonction f JOIN correction_fonction c ON upper(f.libelle) = upper(c.mauvais)) THEN
        RETURN;
    END IF;

    INSERT INTO audit_revision (horodatage, utilisateur_id, utilisateur_nom, origine, request_id, adresse_ip)
    VALUES (now(), NULL, 'Système', 'MIGRATION', v_request, NULL)
    RETURNING id INTO v_rev;

    FOR v_c IN SELECT * FROM correction_fonction LOOP
        SELECT id INTO v_mauvaise FROM fonction WHERE upper(libelle) = upper(v_c.mauvais);
        CONTINUE WHEN v_mauvaise IS NULL;
        SELECT id INTO v_bonne FROM fonction WHERE upper(libelle) = upper(v_c.bon);
        IF v_bonne IS NULL THEN
            UPDATE fonction SET libelle = v_c.bon, version = version + 1 WHERE id = v_mauvaise;
            PERFORM pg_temp.auditer('fonction', v_mauvaise, v_rev, 1);
            v_renommees := v_renommees || jsonb_build_object('fonction', v_mauvaise, 'libelle', v_c.bon);
            CONTINUE;
        END IF;
        FOR v_l IN UPDATE employe SET fonction_id = v_bonne, version = version + 1
                    WHERE fonction_id = v_mauvaise RETURNING id LOOP
            PERFORM pg_temp.auditer('employe', v_l.id, v_rev, 1);
        END LOOP;
        FOR v_l IN UPDATE paie SET fonction_id = v_bonne, version = version + 1
                    WHERE fonction_id = v_mauvaise RETURNING id LOOP
            PERFORM pg_temp.auditer('paie', v_l.id, v_rev, 1);
        END LOOP;
        FOR v_l IN UPDATE heures_supp SET fonction_id = v_bonne, version = version + 1
                    WHERE fonction_id = v_mauvaise RETURNING id LOOP
            PERFORM pg_temp.auditer('heures_supp', v_l.id, v_rev, 1);
        END LOOP;
        PERFORM pg_temp.auditer('fonction', v_mauvaise, v_rev, 2);
        DELETE FROM fonction WHERE id = v_mauvaise;
        v_fusions := v_fusions || jsonb_build_object('absorbee', v_mauvaise, 'conservee', v_bonne);
    END LOOP;

    INSERT INTO audit_revision_entite (revision_id, entite) VALUES
        (v_rev, 'staport.rh.function.entities.Function'),
        (v_rev, 'staport.rh.employee.entities.Employee'),
        (v_rev, 'staport.rh.paie.entities.Paie'),
        (v_rev, 'staport.rh.heuresupp.entities.HeureSupp');

    IF jsonb_array_length(v_fusions) > 0 THEN
        INSERT INTO audit_journal (horodatage, categorie, action, type_operation, resultat, utilisateur_nom, origine,
                                   request_id, nombre_elements, perimetre, revision_id)
        VALUES (now(), 'OPERATION', 'FONCTION_FUSION', 'DELETE', 'SUCCES', 'Système', 'MIGRATION', v_request,
                jsonb_array_length(v_fusions),
                jsonb_build_object('migration', '0015_fonctions_fautes_frappe', 'fusions', v_fusions), v_rev);
    END IF;
    IF jsonb_array_length(v_renommees) > 0 THEN
        INSERT INTO audit_journal (horodatage, categorie, action, type_operation, resultat, utilisateur_nom, origine,
                                   request_id, nombre_elements, perimetre, revision_id)
        VALUES (now(), 'OPERATION', 'REFERENTIEL_NORMALISATION', 'UPDATE', 'SUCCES', 'Système', 'MIGRATION',
                v_request, jsonb_array_length(v_renommees),
                jsonb_build_object('migration', '0015_fonctions_fautes_frappe', 'renommees', v_renommees), v_rev);
    END IF;
END $$;
"""

# Les contraintes « sans espaces extérieurs » de la base d'origine, posées NOT VALID : validées quand les lignes les
# respectent, laissées NOT VALID (avec un avertissement) sinon.
VALIDER = r"""
DO $$
DECLARE
    v_c RECORD;
BEGIN
    FOR v_c IN SELECT conrelid::regclass AS t, conname FROM pg_constraint
                WHERE connamespace = 'public'::regnamespace AND NOT convalidated
                  AND conname LIKE 'ck\_%\_sans\_espaces\_exterieurs' LOOP
        BEGIN
            EXECUTE format('ALTER TABLE %s VALIDATE CONSTRAINT %I', v_c.t, v_c.conname);
        EXCEPTION WHEN check_violation THEN
            RAISE WARNING 'Lignes non conformes : % reste NOT VALID', v_c.conname;
        END;
    END LOOP;
END $$;
"""


def upgrade() -> None:
    op.execute(AUDITER)
    op.execute(CORRIGER)
    op.execute(VALIDER)
    op.execute("DROP FUNCTION pg_temp.auditer(TEXT, BIGINT, BIGINT, INTEGER)")


def downgrade() -> None:
    """Les fusions ne se défont pas (données corrigées) ; une contrainte validée reste juste."""
