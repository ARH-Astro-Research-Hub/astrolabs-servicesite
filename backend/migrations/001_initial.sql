-- Initial schema. Apply once to an empty PostgreSQL database.
BEGIN;

CREATE TABLE chart_calculations (
	id UUID NOT NULL, 
	input_hash VARCHAR(64) NOT NULL, 
	birth_inputs JSONB NOT NULL, 
	ayanamsa VARCHAR(64) NOT NULL, 
	lagna JSONB, 
	planets JSONB, 
	houses JSONB, 
	dasha_tree JSONB, 
	bav JSONB, 
	sav JSONB, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (input_hash)
)

;

CREATE TABLE users (
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id)
)

;

CREATE TABLE profiles (
	id UUID NOT NULL, 
	user_id UUID NOT NULL, 
	name VARCHAR(200) NOT NULL, 
	calculation_id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (user_id, name), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(calculation_id) REFERENCES chart_calculations (id) ON DELETE RESTRICT
)

;
CREATE INDEX ix_profiles_calculation_id ON profiles (calculation_id);
CREATE INDEX ix_profiles_user_id ON profiles (user_id);
COMMIT;
