main()
{
	maps\mp\mp_budavar_fx::main();
	maps\mp\_load::main();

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
}
