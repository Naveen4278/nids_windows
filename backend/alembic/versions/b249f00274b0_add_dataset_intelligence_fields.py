from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
revision: str = 'b249f00274b0'
down_revision: Union[str, Sequence[str], None] = '50038aa4c5bf'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    op.add_column('dataset_metadata', sa.Column('infinite_values_count', sa.JSON(), nullable=True))
    op.add_column('dataset_metadata', sa.Column('duplicate_count', sa.Integer(), server_default='0', nullable=False))
    op.add_column('dataset_metadata', sa.Column('duplicate_percentage', sa.Float(), server_default='0.0', nullable=False))
    op.add_column('dataset_metadata', sa.Column('attack_coverage', sa.JSON(), nullable=True))
    op.add_column('dataset_metadata', sa.Column('feature_schema', sa.JSON(), nullable=True))
    op.add_column('dataset_metadata', sa.Column('quality_score', sa.Float(), nullable=True))
    op.add_column('datasets', sa.Column('is_selected', sa.Boolean(), server_default='false', nullable=False))
    op.add_column('datasets', sa.Column('source_type', sa.String(length=50), server_default='manual_upload', nullable=False))
    op.add_column('datasets', sa.Column('provenance', sa.JSON(), nullable=True))
    op.create_index(op.f('ix_datasets_is_selected'), 'datasets', ['is_selected'], unique=False)

def downgrade() -> None:
    op.drop_index(op.f('ix_datasets_is_selected'), table_name='datasets')
    op.drop_column('datasets', 'provenance')
    op.drop_column('datasets', 'source_type')
    op.drop_column('datasets', 'is_selected')
    op.drop_column('dataset_metadata', 'quality_score')
    op.drop_column('dataset_metadata', 'feature_schema')
    op.drop_column('dataset_metadata', 'attack_coverage')
    op.drop_column('dataset_metadata', 'duplicate_percentage')
    op.drop_column('dataset_metadata', 'duplicate_count')
    op.drop_column('dataset_metadata', 'infinite_values_count')
