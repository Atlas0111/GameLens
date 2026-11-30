-- Synthetic deterministic fixture. Integer cents. Date range is inclusive.
CREATE TABLE players(player_id VARCHAR PRIMARY KEY, registered_on DATE NOT NULL, region VARCHAR NOT NULL);
CREATE TABLE activity(player_id VARCHAR NOT NULL, day DATE NOT NULL, active INTEGER NOT NULL, sessions INTEGER NOT NULL, seconds INTEGER NOT NULL, PRIMARY KEY(player_id,day));
CREATE TABLE purchases(order_id VARCHAR PRIMARY KEY, player_id VARCHAR NOT NULL, day DATE NOT NULL, gross_minor INTEGER NOT NULL, tax_minor INTEGER NOT NULL, fee_minor INTEGER NOT NULL);
CREATE TABLE adjustments(event_id VARCHAR PRIMARY KEY, order_id VARCHAR NOT NULL, day DATE NOT NULL, refund_minor INTEGER NOT NULL, tax_reversal_minor INTEGER NOT NULL, fee_reversal_minor INTEGER NOT NULL, fee_adjustment_minor INTEGER NOT NULL);
INSERT INTO players VALUES ('a','2024-01-01','NA'),('b','2024-01-01','EU'),('c','2024-01-02','NA'),('d','2024-01-08','NA');
INSERT INTO activity VALUES ('a','2024-01-01',1,2,120),('a','2024-01-02',1,1,60),('a','2024-01-08',1,1,180),('b','2024-01-01',1,1,60),('c','2024-01-02',1,1,60),('d','2024-01-08',1,1,60);
INSERT INTO purchases VALUES ('o1','a','2024-01-08',1000,100,150),('o2','a','2024-01-08',500,50,75),('o3','d','2024-01-08',200,20,30);
INSERT INTO adjustments VALUES ('r1','o1','2024-01-09',400,40,60,0),('f1','o1','2024-01-09',0,0,0,10);
