// =============================================================================
// maps/mp/mp_budavar_easter_eggs.gsc
// Call of Duty 2 (Patch 1.3) Vanilla & PAM/zPAM-Safe Interactive Easter Egg UX
//   - 12 Interactive [F] Spots (7 Core Budavar Explorer + 5 Bonus 1943 Spots)
//   - 7/7 Budavar Felfedezo Tracker + Matthias Church Carillon Finale
//   - Toggleable 1943 Officer Radio + Vintage budavar_tactical_map HUD Overlay
//   - Shootable Matthias Church Belfry Bells & Crowned Corvinus Raven Triggers
//   - 0 setText() calls (0 CS_LOCALIZEDSTRINGS leak), 2 precached shaders (< 5)
//   - Pure 7-bit ASCII, 100% wait-free main(), developer 1 + logfile 2 clean!
// =============================================================================

main()
{
	precacheShader("budavar_use_hint");
	precacheShader("budavar_tactical_map");

	level.budavar_spots = [];
	level.budavar_radio_on = false;
	level.budavar_radio_snd = spawn("script_origin", (240, -122, 168));
	level.budavar_tower_snd = spawn("script_origin", (-456, 664, 520));

	// Register 7 Core Budavar Explorer landmarks (0..6) + 5 Bonus 1943 spots (-1)
	budavar_add_spot((220, 888, 100), false, (0, 0, 0), (220, 888, 160), 110, 52, 160, "ee_st_stephen_chime", "Szent Istvan-lovasszobor", "Strobl Alajos 1906-os bronz lovasszobra - a Halaszbastya orzoje.", 6, 0, "");
	budavar_add_spot((864, -398, 68), false, (0, 0, 0), (886, -398, 175), 120, 24, 104, "ee_turul_eagle", "Turul-emlekmu", "Donath Gyula 1905-os bronz Turul-madara Attila kardjaval a Duna felett.", 6, 1, "");
	budavar_add_spot((545, -880, 32), false, (0, 0, 0), (596, -880, 84), 110, -16, 72, "ee_hunting_horn", "Matyas kutja", "Matyas kiraly vadaszkutja (1904) - a budai Trevi-kut a Hunyadi-udvaron.", 6, 2, "");
	budavar_add_spot((86, -1228, 40), true, (298, -1228, 40), (192, -1228, 64), 125, -16, 92, "ee_lion_roar", "Oroszlanos-kapu", "Fadrusz Janos orszemo oroszlanjai a Kiralyi Palota diszkapujaban.", 6, 3, "");
	budavar_add_spot((-80, 880, 96), false, (0, 0, 0), (-80, 880, 148), 120, 52, 136, "ee_trinity_chord", "Szentharomsag-oszlop", "1713-as barokk pestisemlekmu a Szentharomsag ter sziveben.", 6, 4, "");
	budavar_add_spot((-636, 614, 198), false, (0, 0, 0), (-636, 618, 224), 110, 160, 240, "ee_organ_toccata", "Matyas-templom Kiralyi Orgonakarzat", "A koronazasi templom otmanualos nagyorgonaja felzendul a hajora!", 12, 5, "");
	budavar_add_spot((-340, -340, 36), false, (0, 0, 0), (-340, -340, 56), 95, -16, 64, "ee_phone_morse", "1943-as Budapesti Telefonfulke", "M. Kir. Posta vonal (1943): Morze-uzenet erkezett a Budai Varbol!", 8, 6, "");
	budavar_add_spot((238, 362, 36), true, (594, 362, 36), (238, 362, 84), 105, -16, 56, "ee_arpad_blades", "Arpad-kori Vezerszobor", "A honfoglalo magyar vezerek orzik a Schulek-lepcso kapujat.", 5, -1, "");
	budavar_add_spot((-104, -178, 34), true, (152, -152, 34), (-104, -178, 44), 95, -8, 64, "ee_ruszwurm_cup", "Ruszwurm Cukraszda", "1827-es Ruszwurm kremes elfogyasztva! (+moral)", 6, -1, "");
	budavar_add_spot((224, -96, 156), false, (0, 0, 0), (240, -122, 168), 95, 112, 196, "ee_radio_waltz", "1943-as Tiszti Radio & Terkepasztal", "1943-as budapesti radio & varnegyedi taktikai terkep megnyitva!", 2, -1, "radio_map");
	budavar_add_spot((-892, -1000, 48), false, (0, 0, 0), (-908, -1000, 86), 115, -16, 84, "ee_st_stephen_chime", "Szent Istvan-terem", "Az 1900-as Parizsi Vilagkiallitas Nagydijas Zsolnay-terme!", 6, -1, "");
	budavar_add_spot((695, 520, 32), false, (0, 0, 0), (695, 534, 38), 95, -16, 44, "ee_fountain_splash", "Oroszlanfejes Budai Falikut", "Friss budai forrasviz a Halaszbastya falikutjabol!", 5, -1, "");

	thread budavar_watch_connections();
	thread budavar_shootable_targets();
}

budavar_add_spot(pos, has_pos2, pos2, sound_pos, radius, z_min, z_max, sound_alias, title, lore, cooldown, explorer_idx, special_mode)
{
	spot = spawnstruct();
	spot.pos = pos;
	spot.has_pos2 = has_pos2;
	spot.pos2 = pos2;
	spot.sound_pos = sound_pos;
	spot.radius = radius;
	spot.z_min = z_min;
	spot.z_max = z_max;
	spot.sound = sound_alias;
	spot.title = title;
	spot.lore = lore;
	spot.cooldown_ms = cooldown * 1000;
	spot.explorer_idx = explorer_idx;
	spot.special_mode = special_mode;
	spot.next_time = 0;

	if (special_mode == "radio_map")
	{
		spot.snd_ent = level.budavar_radio_snd;
	}
	else
	{
		spot.snd_ent = spawn("script_origin", sound_pos);
	}

	idx = level.budavar_spots.size;
	level.budavar_spots[idx] = spot;
}

budavar_watch_connections()
{
	for (;;)
	{
		level waittill("connected", player);
		if (isDefined(player))
		{
			player thread budavar_player_ux_loop();
		}
	}
}

budavar_player_disconnect_cleanup()
{
	self waittill("disconnect");
	if (isDefined(self))
	{
		if (isDefined(self.budavar_hint_hud))
		{
			self.budavar_hint_hud destroy();
		}
		if (isDefined(self.budavar_map_hud))
		{
			self.budavar_map_hud destroy();
		}
	}
}

budavar_in_sd_bombzone(player)
{
	if (!isDefined(player) || !isDefined(player.origin))
	{
		return false;
	}

	gt = getcvar("g_gametype");
	if (!isDefined(gt) || gt != "sd")
	{
		return false;
	}

	p = player.origin;
	// Bombzone A (East of Szent Istvan pedestal): X[288..400], Y[832..944], Z[64..136]
	if (p[0] >= 280 && p[0] <= 408 && p[1] >= 824 && p[1] <= 952 && p[2] >= 56 && p[2] <= 144)
	{
		return true;
	}
	// Bombzone B (West of Matyas kutja): X[320..464], Y[-960..-816], Z[0..80]
	if (p[0] >= 312 && p[0] <= 472 && p[1] >= -968 && p[1] <= -808 && p[2] >= -8 && p[2] <= 88)
	{
		return true;
	}
	return false;
}

budavar_find_nearest_spot(player)
{
	if (!isDefined(level.budavar_spots) || !isDefined(player) || !isDefined(player.origin))
	{
		return -1;
	}

	pos = player.origin;
	pz = pos[2];
	best_idx = -1;
	best_dist = 999999;

	for (i = 0; i < level.budavar_spots.size; i++)
	{
		spot = level.budavar_spots[i];
		if (!isDefined(spot))
		{
			continue;
		}
		if (pz < spot.z_min || pz > spot.z_max)
		{
			continue;
		}

		d = distance(pos, spot.pos);
		if (isDefined(spot.has_pos2) && spot.has_pos2)
		{
			d2 = distance(pos, spot.pos2);
			if (d2 < d)
			{
				d = d2;
			}
		}

		if (d <= spot.radius && d < best_dist)
		{
			best_dist = d;
			best_idx = i;
		}
	}
	return best_idx;
}

budavar_open_tactical_map()
{
	if (isDefined(self.budavar_map_hud))
	{
		self.budavar_map_hud destroy();
	}

	map_hud = newClientHudElem(self);
	map_hud.alignX = "center";
	map_hud.alignY = "middle";
	map_hud.x = 320;
	map_hud.y = 240;
	map_hud.archived = false;
	map_hud.foreground = true;
	map_hud.sort = 5;
	map_hud.alpha = 0.92;
	map_hud setShader("budavar_tactical_map", 260, 260);

	self.budavar_map_hud = map_hud;
	self.budavar_map_open = true;
	self.budavar_map_until = getTime() + 6500;
}

budavar_close_tactical_map()
{
	if (isDefined(self.budavar_map_hud))
	{
		self.budavar_map_hud destroy();
	}
	self.budavar_map_open = false;
	self.budavar_map_until = 0;
}

budavar_trigger_spot(spot_idx)
{
	if (!isDefined(level.budavar_spots) || spot_idx < 0 || spot_idx >= level.budavar_spots.size)
	{
		return;
	}

	spot = level.budavar_spots[spot_idx];
	if (!isDefined(spot))
	{
		return;
	}

	now = getTime();

	// Special mode: 1943 Officer Radio & Tactical Map Desk (Baroque House 2F)
	if (isDefined(spot.special_mode) && spot.special_mode == "radio_map")
	{
		if (now >= spot.next_time)
		{
			spot.next_time = now + spot.cooldown_ms;
			if (!isDefined(level.budavar_radio_on) || !level.budavar_radio_on)
			{
				level.budavar_radio_on = true;
				if (isDefined(level.budavar_radio_snd))
				{
					level.budavar_radio_snd playLoopSound("ee_radio_waltz");
				}
				self iprintlnbold("^31943-as Tiszti Radio: ^2BEKAPCSOLVA ^7(Budapesti keringo)");
			}
			else
			{
				level.budavar_radio_on = false;
				if (isDefined(level.budavar_radio_snd))
				{
					level.budavar_radio_snd stopLoopSound();
				}
				self iprintlnbold("^31943-as Tiszti Radio: ^1KIKAPCSOLVA");
			}
		}
		self budavar_open_tactical_map();
		self iprintln("^3[" + spot.title + "] ^7" + spot.lore + " (Bezaras: [F] vagy loves)");
		return;
	}

	// Standard interactive monument / 1943 prop spot
	if (now >= spot.next_time)
	{
		spot.next_time = now + spot.cooldown_ms;
		if (isDefined(spot.snd_ent))
		{
			if (isDefined(spot.has_pos2) && spot.has_pos2 && isDefined(self.origin))
			{
				if (distance(self.origin, spot.pos2) < distance(self.origin, spot.pos))
				{
					spot.snd_ent.origin = spot.pos2;
				}
				else
				{
					spot.snd_ent.origin = spot.pos;
				}
			}
			spot.snd_ent playSound(spot.sound);
		}
	}

	self iprintlnbold("^3" + spot.title + ": ^7" + spot.lore);

	// 7/7 Budavar Explorer Tracker (core landmarks explorer_idx 0..6)
	if (isDefined(spot.explorer_idx) && spot.explorer_idx >= 0 && spot.explorer_idx < 7)
	{
		eidx = spot.explorer_idx;
		if (isDefined(self.budavar_found) && (!isDefined(self.budavar_found[eidx]) || !self.budavar_found[eidx]))
		{
			self.budavar_found[eidx] = true;
			self.budavar_found_count = self.budavar_found_count + 1;
			self iprintln("^3[Budavar Felfedezo: " + self.budavar_found_count + "/7] ^7" + spot.title);

			if (self.budavar_found_count == 7)
			{
				if (isDefined(level.budavar_tower_snd))
				{
					level.budavar_tower_snd playSound("ee_budavar_carillon");
				}
				pname = "Felfedezo";
				if (isDefined(self.name))
				{
					pname = self.name;
				}
				iprintlnbold("^3" + pname + " ^7felfedezte az 1943-as Budai Var minden titkat! (7/7)");
			}
		}
	}
}

budavar_player_ux_loop()
{
	self endon("disconnect");

	// Initialize per-player 7/7 Budavar Explorer progress
	self.budavar_found = [];
	for (i = 0; i < 7; i++)
	{
		self.budavar_found[i] = false;
	}
	self.budavar_found_count = 0;
	self.budavar_map_open = false;
	self.budavar_map_until = 0;
	self.budavar_last_use_ms = 0;

	// Create 1 reusable per-player [F] prompt HUD shader (0 setText calls!)
	hint = newClientHudElem(self);
	hint.alignX = "center";
	hint.alignY = "middle";
	hint.x = 320;
	hint.y = 396;
	hint.archived = false;
	hint.foreground = true;
	hint.sort = 2;
	hint.alpha = 0;
	hint setShader("budavar_use_hint", 192, 48);
	self.budavar_hint_hud = hint;

	self thread budavar_player_disconnect_cleanup();

	was_using = false;
	hint_visible = false;

	for (;;)
	{
		wait 0.05;

		is_playing = (isDefined(self.sessionstate) && self.sessionstate == "playing" && isAlive(self));
		if (!is_playing)
		{
			if (hint_visible && isDefined(self.budavar_hint_hud))
			{
				self.budavar_hint_hud.alpha = 0;
				hint_visible = false;
			}
			if (isDefined(self.budavar_map_open) && self.budavar_map_open)
			{
				self budavar_close_tactical_map();
			}
			was_using = false;
			continue;
		}

		now = getTime();
		use_now = self useButtonPressed();
		use_edge = (use_now && !was_using);
		was_using = use_now;

		// Handle open vintage tactical map overlay (6.5s timeout, or immediate close on [F] or fire)
		if (isDefined(self.budavar_map_open) && self.budavar_map_open)
		{
			if (hint_visible && isDefined(self.budavar_hint_hud))
			{
				self.budavar_hint_hud.alpha = 0;
				hint_visible = false;
			}
			if (now >= self.budavar_map_until || use_edge || self attackButtonPressed())
			{
				self budavar_close_tactical_map();
			}
			continue;
		}

		// Never conflict with SD bomb planting / defusing inside Bombzone A or B
		if (budavar_in_sd_bombzone(self))
		{
			if (hint_visible && isDefined(self.budavar_hint_hud))
			{
				self.budavar_hint_hud.alpha = 0;
				hint_visible = false;
			}
			continue;
		}

		spot_idx = budavar_find_nearest_spot(self);
		if (spot_idx >= 0)
		{
			if (!hint_visible && isDefined(self.budavar_hint_hud))
			{
				self.budavar_hint_hud.alpha = 0.88;
				hint_visible = true;
			}
			if (use_edge && (now - self.budavar_last_use_ms) >= 900)
			{
				self.budavar_last_use_ms = now;
				self budavar_trigger_spot(spot_idx);
			}
		}
		else
		{
			if (hint_visible && isDefined(self.budavar_hint_hud))
			{
				self.budavar_hint_hud.alpha = 0;
				hint_visible = false;
			}
		}
	}
}

budavar_shootable_targets()
{
	bell_trigs = getEntArray("budavar_bell_trigger", "targetname");
	if (isDefined(bell_trigs))
	{
		for (i = 0; i < bell_trigs.size; i++)
		{
			if (isDefined(bell_trigs[i]))
			{
				bell_trigs[i] thread budavar_watch_bell_target();
			}
		}
	}

	raven_trigs = getEntArray("budavar_raven_trigger", "targetname");
	if (isDefined(raven_trigs))
	{
		for (i = 0; i < raven_trigs.size; i++)
		{
			if (isDefined(raven_trigs[i]))
			{
				raven_trigs[i] thread budavar_watch_raven_target();
			}
		}
	}
}

budavar_watch_bell_target()
{
	next_ring = 0;
	for (;;)
	{
		self waittill("damage", dmg, attacker);
		now = getTime();
		if (now < next_ring)
		{
			continue;
		}
		next_ring = now + 4000;

		if (isDefined(level.budavar_tower_snd))
		{
			level.budavar_tower_snd playSound("budavar_church_bell");
		}
		if (isDefined(attacker) && isPlayer(attacker) && isDefined(attacker.name))
		{
			iprintln("^3" + attacker.name + " ^7megkonditotta a Matyas-templom harangjat!");
		}
	}
}

budavar_watch_raven_target()
{
	next_ring = 0;
	for (;;)
	{
		self waittill("damage", dmg, attacker);
		now = getTime();
		if (now < next_ring)
		{
			continue;
		}
		next_ring = now + 4000;

		if (isDefined(level.budavar_tower_snd))
		{
			level.budavar_tower_snd playSound("budavar_church_bell");
		}
		if (isDefined(attacker) && isPlayer(attacker) && isDefined(attacker.name))
		{
			iprintln("^3" + attacker.name + " ^7eltalalta Matyas kiraly koronas hollojat! A harang megkondul!");
		}
	}
}
