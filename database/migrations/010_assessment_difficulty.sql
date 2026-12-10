ALTER TABLE assessments ADD COLUMN difficulty INTEGER CHECK (difficulty BETWEEN 1 AND 3);
