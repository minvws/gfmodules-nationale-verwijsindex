-- Store the organization identifiers in admin as external ids that carry their type (`<type>:<identifier>`).
--
-- organizations.external_id is always a URA number: ura:<URA>.
-- certificates.organization_identifier only held OIN numbers so far: oin:<OIN>. The nvi-beheer-api also accepts the
-- ura: and kvk: types for new certificates.
--
-- Values that already carry a type are left alone. tools/migrate_beheer_data.py applies the same update after it
-- copied the beheer data, as it runs after the migrations.
UPDATE admin.organizations
SET external_id = 'ura:' || external_id
WHERE position(':' IN external_id) = 0;

UPDATE admin.certificates
SET organization_identifier = 'oin:' || organization_identifier
WHERE organization_identifier IS NOT NULL
    AND position(':' IN organization_identifier) = 0;
