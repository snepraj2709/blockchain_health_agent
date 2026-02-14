/* eslint-disable camelcase */

exports.shorthands = undefined;

/**
 * @param {import('node-pg-migrate').MigrationBuilder} pgm
 */
exports.up = (pgm) => {
  pgm.createExtension('pgcrypto', { ifNotExists: true });

  pgm.createTable('users', {
    id: {
      type: 'uuid',
      primaryKey: true,
      notNull: true,
      default: pgm.func('gen_random_uuid()')
    },
    created_at: {
      type: 'timestamptz',
      notNull: true,
      default: pgm.func('NOW()')
    },
    updated_at: {
      type: 'timestamptz',
      notNull: true,
      default: pgm.func('NOW()')
    }
  });

  pgm.createTable('reports', {
    id: {
      type: 'uuid',
      primaryKey: true,
      notNull: true,
      default: pgm.func('gen_random_uuid()')
    },
    user_id: {
      type: 'uuid',
      notNull: true,
      references: 'users(id)',
      onDelete: 'CASCADE'
    },
    file_name: {
      type: 'text',
      notNull: true
    },
    mime_type: {
      type: 'text',
      notNull: true
    },
    size_bytes: {
      type: 'integer',
      notNull: true
    },
    sha256: {
      type: 'char(64)',
      notNull: true
    },
    created_at: {
      type: 'timestamptz',
      notNull: true,
      default: pgm.func('NOW()')
    },
    updated_at: {
      type: 'timestamptz',
      notNull: true,
      default: pgm.func('NOW()')
    }
  });

  pgm.createTable('biomarker_records', {
    id: {
      type: 'uuid',
      primaryKey: true,
      notNull: true,
      default: pgm.func('gen_random_uuid()')
    },
    user_id: {
      type: 'uuid',
      notNull: true,
      references: 'users(id)',
      onDelete: 'CASCADE'
    },
    report_id: {
      type: 'uuid',
      notNull: true,
      references: 'reports(id)',
      onDelete: 'CASCADE'
    },
    biomarker_name: {
      type: 'text',
      notNull: true
    },
    value: {
      type: 'double precision',
      notNull: true
    },
    unit: {
      type: 'text',
      notNull: true
    },
    observed_at: {
      type: 'timestamptz',
      notNull: true
    },
    reference_low: {
      type: 'double precision'
    },
    reference_high: {
      type: 'double precision'
    },
    created_at: {
      type: 'timestamptz',
      notNull: true,
      default: pgm.func('NOW()')
    }
  });

  pgm.createTable('alerts', {
    id: {
      type: 'uuid',
      primaryKey: true,
      notNull: true,
      default: pgm.func('gen_random_uuid()')
    },
    user_id: {
      type: 'uuid',
      notNull: true,
      references: 'users(id)',
      onDelete: 'CASCADE'
    },
    biomarker_name: {
      type: 'text',
      notNull: true
    },
    kind: {
      type: 'text',
      notNull: true
    },
    severity: {
      type: 'text',
      notNull: true
    },
    title: {
      type: 'text',
      notNull: true
    },
    message: {
      type: 'text',
      notNull: true
    },
    status: {
      type: 'text',
      notNull: true,
      default: 'open'
    },
    created_at: {
      type: 'timestamptz',
      notNull: true,
      default: pgm.func('NOW()')
    },
    updated_at: {
      type: 'timestamptz',
      notNull: true,
      default: pgm.func('NOW()')
    }
  });

  pgm.addConstraint('alerts', 'alerts_kind_check', {
    check: `kind IN ('out_of_range', 'trend')`
  });

  pgm.addConstraint('reports', 'reports_size_bytes_positive_check', {
    check: 'size_bytes > 0'
  });

  pgm.addConstraint('alerts', 'alerts_status_check', {
    check: `status IN ('open', 'resolved')`
  });

  pgm.addConstraint('alerts', 'alerts_severity_check', {
    check: `severity IN ('low', 'medium', 'high')`
  });

  pgm.sql(
    'CREATE INDEX biomarker_records_user_name_observed_idx ON biomarker_records (user_id, biomarker_name, observed_at DESC)'
  );

  pgm.sql(
    'CREATE INDEX alerts_user_status_created_idx ON alerts (user_id, status, created_at DESC)'
  );

  pgm.sql('CREATE INDEX reports_user_created_idx ON reports (user_id, created_at DESC)');
};

/**
 * @param {import('node-pg-migrate').MigrationBuilder} pgm
 */
exports.down = (pgm) => {
  pgm.dropTable('alerts');
  pgm.dropTable('biomarker_records');
  pgm.dropTable('reports');
  pgm.dropTable('users');
};
