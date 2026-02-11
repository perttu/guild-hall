-- Migration: 144_fix_streak_trigger_status.sql
-- Description: Fix streak trigger to check status='submitted' instead of 'pending_review'
-- Context: Migration 133 used wrong status value. Codebase uses 'submitted' for objective submission.

-- Drop existing trigger
DROP TRIGGER IF EXISTS streak_on_objective_submit ON user_objectives;

-- Recreate trigger function with correct status check
CREATE OR REPLACE FUNCTION trigger_streak_on_objective_submit()
RETURNS TRIGGER AS $$
BEGIN
  -- Only trigger when status changes to 'submitted'
  IF NEW.status = 'submitted' AND (OLD IS NULL OR OLD.status IS DISTINCT FROM 'submitted') THEN
    PERFORM update_user_streak(NEW.user_id);
  END IF;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Recreate trigger
CREATE TRIGGER streak_on_objective_submit
  AFTER INSERT OR UPDATE ON user_objectives
  FOR EACH ROW
  EXECUTE FUNCTION trigger_streak_on_objective_submit();

COMMENT ON FUNCTION trigger_streak_on_objective_submit() IS 'Update user streak when objective evidence is submitted (US-027)';
