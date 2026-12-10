from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
revision: str = 'aba94d75f5a0'
down_revision: Union[str, Sequence[str], None] = '706e485e1b0d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    op.create_table('model_selection_history', sa.Column('policy', sa.String(length=100), nullable=False), sa.Column('policy_weights', sa.JSON(), nullable=True), sa.Column('selected_model_version_id', sa.UUID(), nullable=False), sa.Column('previous_model_version_id', sa.UUID(), nullable=True), sa.Column('selection_score', sa.Float(), nullable=False), sa.Column('explanation', sa.JSON(), nullable=True), sa.Column('candidate_rankings', sa.JSON(), nullable=True), sa.Column('environment', sa.String(length=50), nullable=False), sa.Column('action_type', sa.String(length=50), nullable=False), sa.Column('id', sa.UUID(), nullable=False), sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False), sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False), sa.ForeignKeyConstraint(['previous_model_version_id'], ['model_versions.id'], ondelete='SET NULL'), sa.ForeignKeyConstraint(['selected_model_version_id'], ['model_versions.id'], ondelete='CASCADE'), sa.PrimaryKeyConstraint('id'))

def downgrade() -> None:
    op.drop_table('model_selection_history')
