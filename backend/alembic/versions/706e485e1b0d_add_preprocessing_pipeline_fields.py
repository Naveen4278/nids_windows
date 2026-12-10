from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
revision: str = '706e485e1b0d'
down_revision: Union[str, Sequence[str], None] = 'b249f00274b0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    op.add_column('preprocessing_runs', sa.Column('target_mode', sa.String(length=50), server_default='binary', nullable=False))
    op.add_column('preprocessing_runs', sa.Column('feature_selection_strategy', sa.String(length=50), server_default='variance_threshold', nullable=False))
    op.add_column('preprocessing_runs', sa.Column('imbalance_strategy', sa.String(length=50), server_default='class_weight', nullable=False))
    op.add_column('preprocessing_runs', sa.Column('output_parquet_dir', sa.String(length=1024), nullable=True))
    op.add_column('preprocessing_runs', sa.Column('preprocessor_artifact_path', sa.String(length=1024), nullable=True))
    op.add_column('preprocessing_runs', sa.Column('feature_names', sa.JSON(), nullable=True))
    op.add_column('preprocessing_runs', sa.Column('feature_count_out', sa.Integer(), nullable=True))
    op.add_column('preprocessing_runs', sa.Column('train_records_count', sa.Integer(), nullable=True))
    op.add_column('preprocessing_runs', sa.Column('val_records_count', sa.Integer(), nullable=True))
    op.add_column('preprocessing_runs', sa.Column('test_records_count', sa.Integer(), nullable=True))
    op.add_column('preprocessing_runs', sa.Column('class_distribution_out', sa.JSON(), nullable=True))
    op.add_column('preprocessing_runs', sa.Column('leakage_check_passed', sa.Boolean(), server_default='true', nullable=False))
    op.add_column('preprocessing_runs', sa.Column('metadata_summary', sa.JSON(), nullable=True))
    op.create_index(op.f('ix_preprocessing_runs_dataset_id'), 'preprocessing_runs', ['dataset_id'], unique=False)

def downgrade() -> None:
    op.drop_index(op.f('ix_preprocessing_runs_dataset_id'), table_name='preprocessing_runs')
    op.drop_column('preprocessing_runs', 'metadata_summary')
    op.drop_column('preprocessing_runs', 'leakage_check_passed')
    op.drop_column('preprocessing_runs', 'class_distribution_out')
    op.drop_column('preprocessing_runs', 'test_records_count')
    op.drop_column('preprocessing_runs', 'val_records_count')
    op.drop_column('preprocessing_runs', 'train_records_count')
    op.drop_column('preprocessing_runs', 'feature_count_out')
    op.drop_column('preprocessing_runs', 'feature_names')
    op.drop_column('preprocessing_runs', 'preprocessor_artifact_path')
    op.drop_column('preprocessing_runs', 'output_parquet_dir')
    op.drop_column('preprocessing_runs', 'imbalance_strategy')
    op.drop_column('preprocessing_runs', 'feature_selection_strategy')
    op.drop_column('preprocessing_runs', 'target_mode')
