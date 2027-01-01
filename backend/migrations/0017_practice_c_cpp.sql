-- C and C++ join Python and JavaScript for practice problems.
ALTER TABLE practice_tries DROP CONSTRAINT practice_tries_language_check;
ALTER TABLE practice_tries ADD CONSTRAINT practice_tries_language_check
  CHECK (language IN ('python', 'javascript', 'cpp', 'c'));
