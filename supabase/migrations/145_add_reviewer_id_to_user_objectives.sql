-- Migration: Add reviewer_id to user_objectives table
-- Story: US-033 - GM Evidence Approval/Rejection
-- Description: Add reviewer_id field to track which GM reviewed the evidence

-- Add reviewer_id column
ALTER TABLE user_objectives
ADD COLUMN reviewer_id UUID REFERENCES users(id) ON DELETE SET NULL;

-- Add index for reviewer_id for efficient queries
CREATE INDEX idx_user_objectives_reviewer_id ON user_objectives(reviewer_id);

-- Add comment for documentation
COMMENT ON COLUMN user_objectives.reviewer_id IS 'UUID of the GM user who approved or rejected the evidence';
