from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
revision: str = '61076873d71c'
down_revision: Union[str, Sequence[str], None] = 'aba94d75f5a0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    op.create_table('model_explanation_history', sa.Column('model_version_id', sa.UUID(), nullable=False), sa.Column('prediction_id', sa.UUID(), nullable=True), sa.Column('explanation_type', sa.Enum('GLOBAL', 'LOCAL', name='explanationtype'), nullable=False), sa.Column('baseline_value', sa.Float(), nullable=False), sa.Column('output_value', sa.Float(), nullable=False), sa.Column('feature_attributions', sa.JSON(), nullable=False), sa.Column('sample_features', sa.JSON(), nullable=True), sa.Column('summary_notes', sa.String(length=1024), nullable=True), sa.Column('id', sa.UUID(), nullable=False), sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False), sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False), sa.ForeignKeyConstraint(['model_version_id'], ['model_versions.id'], ondelete='CASCADE'), sa.ForeignKeyConstraint(['prediction_id'], ['predictions.id'], ondelete='SET NULL'), sa.PrimaryKeyConstraint('id'))

def downgrade() -> None:
    op.drop_table('model_explanation_history')
