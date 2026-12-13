main()
{
	precacheFX();
	spawnWorldFX();
}

precacheFX()
{
	level._effect["kubel_fire"] = loadfx("fx/fire/tank_fire_engine.efx");
	level._effect["casemate_mist"] = loadfx("fx/misc/fogbank_small_duhoc.efx");
	level._effect["plaza_dust"] = loadfx("fx/dust/dust_wind_eldaba.efx");
}

spawnWorldFX()
{
	maps\mp\_fx::loopfx("kubel_fire", (456, 64, 28), 0.8, (456, 64, 38));
	maps\mp\_fx::loopfx("casemate_mist", (-624, 0, -116), 2.5, (-624, 0, -106));
	maps\mp\_fx::loopfx("plaza_dust", (220, 740, 82), 3.2, (220, 740, 92));
	maps\mp\_fx::loopfx("plaza_dust", (192, -880, 18), 3.5, (192, -880, 28));
}
