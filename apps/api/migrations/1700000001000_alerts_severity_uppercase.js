/* eslint-disable camelcase */

exports.shorthands = undefined;

/**
 * @param {import('node-pg-migrate').MigrationBuilder} pgm
 */
exports.up = (pgm) => {
  pgm.sql('UPDATE alerts SET severity = UPPER(severity);');

  pgm.dropConstraint('alerts', 'alerts_severity_check', { ifExists: true });
  pgm.addConstraint('alerts', 'alerts_severity_check', {
    check: `severity IN ('LOW', 'MEDIUM', 'HIGH')`
  });

  pgm.sql(
    `
      CREATE INDEX IF NOT EXISTS alerts_open_dedupe_idx
      ON alerts (user_id, biomarker_name, kind, severity, message)
      WHERE status = 'open'
    `
  );
};

/**
 * @param {import('node-pg-migrate').MigrationBuilder} pgm
 */
exports.down = (pgm) => {
  pgm.sql('DROP INDEX IF EXISTS alerts_open_dedupe_idx;');

  pgm.sql('UPDATE alerts SET severity = LOWER(severity);');

  pgm.dropConstraint('alerts', 'alerts_severity_check', { ifExists: true });
  pgm.addConstraint('alerts', 'alerts_severity_check', {
    check: `severity IN ('low', 'medium', 'high')`
  });
};
