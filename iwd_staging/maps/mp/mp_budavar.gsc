main()
{
	maps\mp\mp_budavar_fx::main();
	maps\mp\_load::main();
	maps\mp\mp_budavar_easter_eggs::main();

	game["allies"] = "american";
	game["axis"] = "german";
	game["attackers"] = "allies";
	game["defenders"] = "axis";
	game["american_soldiertype"] = "normandy";
	game["german_soldiertype"] = "normandy";

	ambientPlay("ambient_france");

	// Sunny clear Budapest summer day with multi-plane CoD2 atmospheric perspective matching sky_toujane & R=4450 horizon
	setExpFog(0.000090, 0.78, 0.85, 0.93, 0);
	setcvar("r_glowbloomintensity0", "0.30");
	setcvar("r_glowbloomintensity1", "0.30");
	setcvar("r_glowskybleedintensity0", "0.28");

	// Stock CoD2 1.3 HQ radio array (matches mp_burgundy.gsc / mp_carentan.gsc / mp_rhine.gsc!)
	if (getcvar("g_gametype") == "hq")
	{
		level.radio = [];
		level.radio[0] = spawn("script_model", (240, 720, 64));
		level.radio[0].angles = (0, 0, 0);
		level.radio[0].targetname = "hqradio";

		level.radio[1] = spawn("script_model", (816, 32, 40));
		level.radio[1].angles = (0, 180, 0);
		level.radio[1].targetname = "hqradio";

		level.radio[2] = spawn("script_model", (32, -80, 2));
		level.radio[2].angles = (0, 90, 0);
		level.radio[2].targetname = "hqradio";

		level.radio[3] = spawn("script_model", (-624, 0, -128));
		level.radio[3].angles = (0, 0, 0);
		level.radio[3].targetname = "hqradio";

		level.radio[4] = spawn("script_model", (224, -960, 0));
		level.radio[4].angles = (0, 180, 0);
		level.radio[4].targetname = "hqradio";
	}

	// v2.0 3D spatial ambient soundscape emitters (strictly wait-free in main(), developer 1 + logfile 2 clean!)
	snd_church = spawn("script_origin", (-636, 940, 160));
	snd_church playLoopSound("budavar_church_gregorian");

	snd_fountain = spawn("script_origin", (560, -880, 56));
	snd_fountain playLoopSound("budavar_fountain_water");

	snd_wind = spawn("script_origin", (790, -180, 120));
	snd_wind playLoopSound("budavar_danube_wind");

	snd_kazamata = spawn("script_origin", (-624, 0, -64));
	snd_kazamata playLoopSound("budavar_kazamata_drip");

	thread budavar_church_bell_loop();
}

budavar_church_bell_loop()
{
	bell = spawn("script_origin", (-456, 664, 520));
	wait 35;
	for (;;)
	{
		bell playSound("budavar_church_bell");
		wait 90;
	}
}
