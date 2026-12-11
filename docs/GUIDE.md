# MineSim Achievement Guide

Every achievement belongs to one of eleven tabs: Code, Mining, Business, Trading, Industry, Fleet, Explorer, Data, Engineering, Depths and Collection. An achievement becomes available once its parent is completed. Completing it grants the rewards and unlocks listed below.

## Code

### Hello, Miner (`hello_miner`)

Run a script to completion.

**Criteria:** `scripts_finished` reaches 1.

**Rewards:** function `inventory`

**Unlocks:** function `inventory`

### Welcome Aboard (`welcome`)

Finish the first-run guide.

**Criteria:** `tutorial_done` reaches 1.

**Rewards:** +200 money

**Unlocks:** Nothing.

### Wanderer (`wanderer`)

Move 200 tiles.

**Requires:** Hello, Miner

**Criteria:** `tiles_moved` reaches 200.

**Rewards:** module `random`

**Unlocks:** module `random`

### Scout (`scout`)

Make 50 mining attempts.

**Requires:** Wanderer

**Criteria:** `attempts:any` reaches 50.

**Rewards:** function `scan`; example `03_ore_hunter`

**Unlocks:** function `scan`; example `03_ore_hunter`

### Data Driven (`data_driven`)

Make 200 mining attempts.

**Requires:** Scout

**Criteria:** `attempts:any` reaches 200.

**Rewards:** function `stats`; module `statistics`

**Unlocks:** function `stats`; module `statistics`

### Your Own Function (`custom_function`)

Write a script that defines a function.

**Requires:** Hello, Miner

**Criteria:** A script defines a function.

**Rewards:** module `collections`; module `heapq`

**Unlocks:** module `collections`; module `heapq`

### Clockwork (`clockwork`)

Finish five scripts.

**Requires:** Hello, Miner

**Criteria:** `scripts_finished` reaches 5.

**Rewards:** function `tick`

**Unlocks:** function `tick`

### Bring Your Tools (`import_it`)

Use an import in a script.

**Requires:** Your Own Function

**Criteria:** A script uses `uses_import`.

**Rewards:** module `itertools`

**Unlocks:** module `itertools`

### One-Liner (`one_liner`)

Use a comprehension in a script.

**Requires:** Bring Your Tools

**Criteria:** A script uses `uses_comprehension`.

**Rewards:** module `functools`

**Unlocks:** module `functools`

### Object Oriented (`own_class`)

Define a class in a script.

**Requires:** One-Liner

**Criteria:** A script uses `uses_class`.

**Rewards:** module `dataclasses`; example `08_dataclass_logbook`

**Unlocks:** module `dataclasses`; example `08_dataclass_logbook`

### Safe Hands (`safe_hands`)

Use try/except in a script.

**Requires:** Object Oriented

**Criteria:** A script uses `uses_try`.

**Rewards:** module `typing`

**Unlocks:** module `typing`

### Down the Rabbit Hole (`recursion`)

Write a recursive function.

**Requires:** Your Own Function

**Criteria:** A script uses `uses_recursion`.

**Rewards:** +200 money

**Unlocks:** Nothing.

## Mining

### First Dig (`first_dig`)

Mine your first ore.

**Criteria:** `mined:any` reaches 1.

**Rewards:** ore `coal`; function `sell`

**Unlocks:** ore `coal`; function `sell`

### Coal Miner (`coal_miner`)

Mine 20 coal.

**Requires:** First Dig

**Criteria:** `mined:coal` reaches 20.

**Rewards:** ore `copper`

**Unlocks:** ore `copper`

### Copper Age (`copper_age`)

Mine 20 copper.

**Requires:** Coal Miner

**Criteria:** `mined:copper` reaches 20.

**Rewards:** ore `iron`; skin `copper_core`

**Unlocks:** ore `iron`; skin `copper_core`

### Iron Will (`iron_will`)

Mine 20 iron.

**Requires:** Copper Age

**Criteria:** `mined:iron` reaches 20.

**Rewards:** ore `silver`; skin `steel_walker`

**Unlocks:** ore `silver`; skin `steel_walker`

### Silver Lining (`silver_lining`)

Mine 20 silver.

**Requires:** Iron Will

**Criteria:** `mined:silver` reaches 20.

**Rewards:** ore `gold`

**Unlocks:** ore `gold`

### Gold Rush (`gold_rush`)

Mine 10 gold.

**Requires:** Silver Lining

**Criteria:** `mined:gold` reaches 10.

**Rewards:** ore `ruby`; skin `golden_hauler`; example `06_farm_ruby`

**Unlocks:** ore `ruby`; skin `golden_hauler`; example `06_farm_ruby`

### Know Your Limits (`know_your_limits`)

Try to mine an ore that is too hard.

**Requires:** Coal Miner

**Criteria:** `fail:tool_too_weak` reaches 1.

**Rewards:** function `inspect`

**Unlocks:** function `inspect`

### Appraiser (`appraiser`)

Mine three different ores.

**Requires:** Coal Miner

**Criteria:** `unique_ores_mined` reaches 3.

**Rewards:** function `ore_info`

**Unlocks:** function `ore_info`

### Patience (`patience`)

See a mined tile regenerate.

**Requires:** First Dig

**Criteria:** `regens` reaches 1.

**Rewards:** function `wait`; example `07_regen_cycle`

**Unlocks:** function `wait`; example `07_regen_cycle`

### Lucky Strike (`lucky_strike`)

Succeed five mining attempts in a row.

**Requires:** Copper Age

**Criteria:** `streak` reaches 5.

**Rewards:** +150 money

**Unlocks:** Nothing.

### Better Luck Next Time (`unlucky`)

Miss eight mining attempts in a row.

**Requires:** Copper Age

**Criteria:** `fail_streak` reaches 8.

**Rewards:** +25 money

**Unlocks:** Nothing.

### Ruby Hunter (`ruby_hunter`)

Mine a ruby.

**Requires:** Gold Rush

**Criteria:** `mined:ruby` reaches 1.

**Rewards:** skin `ruby_runner`; +1000 money

**Unlocks:** skin `ruby_runner`

### Completionist (`completionist`)

Mine all seven ores.

**Requires:** Ruby Hunter

**Criteria:** `unique_ores_mined` reaches 7.

**Rewards:** +2000 money

**Unlocks:** Nothing.

## Business

### First Sale (`first_sale`)

Sell ore for money.

**Criteria:** `sales` reaches 1.

**Rewards:** function `buy_upgrade`; upgrade `backpack`; example `02_sweep_and_sell`

**Unlocks:** function `buy_upgrade`; upgrade `backpack`; example `02_sweep_and_sell`

### Pocket Change (`pocket_change`)

Earn 100 money from selling ore.

**Requires:** First Sale

**Criteria:** `money_earned` reaches 100.

**Rewards:** upgrade `pickaxe`

**Unlocks:** upgrade `pickaxe`

### Investor (`investor`)

Earn 1000 money from selling ore.

**Requires:** Pocket Change

**Criteria:** `money_earned` reaches 1000.

**Rewards:** upgrade `motor`; upgrade `scanner`

**Unlocks:** upgrade `motor`; upgrade `scanner`

### Tycoon (`tycoon`)

Earn 10000 money from selling ore.

**Requires:** Investor

**Criteria:** `money_earned` reaches 10000.

**Rewards:** +500 money

**Unlocks:** Nothing.

### Big Haul (`big_haul`)

Earn 100 money in a single sale.

**Requires:** First Sale

**Criteria:** `largest_sale` reaches 100.

**Rewards:** +100 money

**Unlocks:** Nothing.

### Wholesale (`wholesale`)

Earn 1000 money in a single sale.

**Requires:** Big Haul

**Criteria:** `largest_sale` reaches 1000.

**Rewards:** +500 money

**Unlocks:** Nothing.

### Diversified Portfolio (`diversified`)

Sell four different ores at once.

**Requires:** First Sale

**Criteria:** `ores_in_one_sale` reaches 4.

**Rewards:** +200 money

**Unlocks:** Nothing.

### Upgrade Addict (`upgrader`)

Buy five upgrade levels.

**Requires:** Pocket Change

**Criteria:** `upgrades_bought` reaches 5.

**Rewards:** +300 money

**Unlocks:** Nothing.

## Trading

### Storage Unit (`storage_unit`)

Sell ore five times.

**Criteria:** `sales` reaches 5.

**Rewards:** feature `warehouse`; function `unload`; function `stock`; function `sell_stock`; upgrade `warehouse`

**Unlocks:** function `unload`; function `stock`; function `sell_stock`; upgrade `warehouse`; feature `warehouse`

### Market Watcher (`market_watcher`)

Unload a miner into the warehouse three times.

**Requires:** Storage Unit

**Criteria:** `unloads` reaches 3.

**Rewards:** feature `market`; function `price`; function `prices`

**Unlocks:** function `price`; function `prices`; feature `market`

### Chartist (`chartist`)

Read the market price 25 times.

**Requires:** Market Watcher

**Criteria:** `api:price` reaches 25.

**Rewards:** function `price_history`; module `bisect`

**Unlocks:** function `price_history`; module `bisect`

### Sell High (`sell_high`)

Sell 20 items while the market index is at least 1.25.

**Requires:** Market Watcher

**Criteria:** `sold_high` reaches 20.

**Rewards:** +500 money

**Unlocks:** Nothing.

### Hoarder (`hoarder`)

Store 300 items in the warehouse.

**Requires:** Storage Unit

**Criteria:** `warehouse_peak` reaches 300.

**Rewards:** +300 money

**Unlocks:** Nothing.

### Trend Follower (`trend_follower`)

Read the price history 20 times.

**Requires:** Chartist

**Criteria:** `api:price_history` reaches 20.

**Rewards:** module `operator`; example `09_market_watcher`; example `15_price_forecast`

**Unlocks:** module `operator`; example `09_market_watcher`; example `15_price_forecast`

### First Order (`first_order`)

Earn 2000 money from sales.

**Requires:** Storage Unit

**Criteria:** `money_earned` reaches 2000.

**Rewards:** feature `contracts`; function `contracts`; function `deliver`; upgrade `contract_board`

**Unlocks:** function `contracts`; function `deliver`; upgrade `contract_board`; feature `contracts`

### Contract Runner (`contract_runner`)

Complete three delivery contracts.

**Requires:** First Order

**Criteria:** `contracts_done` reaches 3.

**Rewards:** example `11_contract_runner`

**Unlocks:** example `11_contract_runner`

### Big Client (`big_client`)

Earn 20000 money from contracts.

**Requires:** Contract Runner

**Criteria:** `contract_reward_total` reaches 20000.

**Rewards:** +2500 money

**Unlocks:** Nothing.

### Corporate Favorite (`corporate_favorite`)

Complete fifteen delivery contracts.

**Requires:** Contract Runner

**Criteria:** `contracts_done` reaches 15.

**Rewards:** +4000 money

**Unlocks:** Nothing.

### Market Master (`market_master`)

Earn 50000 money from sales.

**Requires:** Sell High

**Criteria:** `money_earned` reaches 50000.

**Rewards:** +5000 money

**Unlocks:** Nothing.

## Industry

### Smelter (`smelter`)

Mine 30 copper.

**Criteria:** `mined:copper` reaches 30.

**Rewards:** feature `refinery`; function `recipes`; function `refine`; function `refinery`; recipe `copper_bar`; upgrade `furnace`

**Unlocks:** function `recipes`; function `refine`; function `refinery`; upgrade `furnace`; recipe `copper_bar`; feature `refinery`

### Iron Works (`iron_works`)

Refine five copper bars.

**Requires:** Smelter

**Criteria:** `recipe:copper_bar` reaches 5.

**Rewards:** recipe `iron_bar`

**Unlocks:** recipe `iron_bar`

### Steel Age (`steel_age`)

Refine five iron bars.

**Requires:** Iron Works

**Criteria:** `recipe:iron_bar` reaches 5.

**Rewards:** recipe `steel_bar`

**Unlocks:** recipe `steel_bar`

### Silversmith (`silversmith`)

Mine 10 silver.

**Requires:** Iron Works

**Criteria:** `mined:silver` reaches 10.

**Rewards:** recipe `silver_bar`

**Unlocks:** recipe `silver_bar`

### Goldsmith (`goldsmith`)

Mine 10 gold.

**Requires:** Silversmith

**Criteria:** `mined:gold` reaches 10.

**Rewards:** recipe `gold_bar`

**Unlocks:** recipe `gold_bar`

### Lapidary (`lapidary`)

Mine five rubies.

**Requires:** Goldsmith

**Criteria:** `mined:ruby` reaches 5.

**Rewards:** recipe `cut_ruby`

**Unlocks:** recipe `cut_ruby`

### Bar Factory (`bar_factory`)

Produce 50 refined bars.

**Requires:** Steel Age

**Criteria:** `bars_made` reaches 50.

**Rewards:** +1500 money

**Unlocks:** Nothing.

### Production Line (`production_line`)

Start 30 refinery jobs.

**Requires:** Steel Age

**Criteria:** `api:refine` reaches 30.

**Rewards:** example `10_refine_everything`

**Unlocks:** example `10_refine_everything`

## Fleet

### Second Pair of Hands (`second_pair_of_hands`)

Earn 3000 money from sales.

**Criteria:** `money_earned` reaches 3000.

**Rewards:** feature `miners`; function `miner_id`; function `miners`; function `spawn_miner`; function `kill_miner`; function `assign`; upgrade `miner_bay`

**Unlocks:** function `miner_id`; function `miners`; function `spawn_miner`; function `kill_miner`; function `assign`; upgrade `miner_bay`; feature `miners`

### Teamwork (`first_miner`)

Spawn your first miner.

**Requires:** Second Pair of Hands

**Criteria:** `miners_spawned` reaches 1.

**Rewards:** function `shared_get`; function `shared_set`; example `12_two_miners`

**Unlocks:** function `shared_get`; function `shared_set`; example `12_two_miners`

### Small Fleet (`small_fleet`)

Have three miners alive at once.

**Requires:** Teamwork

**Criteria:** `max_miners_alive` reaches 3.

**Rewards:** +1000 money

**Unlocks:** Nothing.

### Swarm (`swarm`)

Have five miners alive at once.

**Requires:** Small Fleet

**Criteria:** `max_miners_alive` reaches 5.

**Rewards:** +3000 money

**Unlocks:** Nothing.

### Message Board (`message_board`)

Write to the shared store 50 times.

**Requires:** Teamwork

**Criteria:** `api:shared_set` reaches 50.

**Rewards:** example `16_fleet_manager`

**Unlocks:** example `16_fleet_manager`

### Inheritance (`inheritance`)

Write a script that uses inheritance.

**Requires:** Teamwork

**Criteria:** A script uses `uses_inheritance`.

**Rewards:** module `abc`; module `enum`; example `13_worker_classes`

**Unlocks:** module `abc`; module `enum`; example `13_worker_classes`

## Explorer

### Far From Home (`far_from_home`)

Reach distance 20 from the base.

**Criteria:** `max_distance` reaches 20.

**Rewards:** function `distance`

**Unlocks:** function `distance`

### Deep Diver (`deep_diver`)

Reach distance 40 from the base.

**Requires:** Far From Home

**Criteria:** `max_distance` reaches 40.

**Rewards:** function `biome`; example `04_explorer_spiral`

**Unlocks:** function `biome`; example `04_explorer_spiral`

### Crystal Hunter (`crystal_hunter`)

Visit the Crystal Caverns.

**Requires:** Deep Diver

**Criteria:** `biome:crystal_caverns` reaches 1.

**Rewards:** +500 money

**Unlocks:** Nothing.

### Cartographer (`cartographer`)

Visit three different biomes.

**Requires:** Deep Diver

**Criteria:** `biomes_visited` reaches 3.

**Rewards:** +300 money

**Unlocks:** Nothing.

### Marathon (`marathon`)

Move 2000 tiles.

**Requires:** Far From Home

**Criteria:** `tiles_moved` reaches 2000.

**Rewards:** +300 money

**Unlocks:** Nothing.

### News Reader (`news_reader`)

See three world events.

**Requires:** Far From Home

**Criteria:** `events_started` reaches 3.

**Rewards:** function `events`

**Unlocks:** function `events`

### Prospector (`prospector`)

Mine 10 items inside rich veins.

**Requires:** News Reader

**Criteria:** `rich_vein_mined` reaches 10.

**Rewards:** example `14_event_hunter`; +400 money

**Unlocks:** example `14_event_hunter`

### Stuck in the Mud (`stuck_in_the_mud`)

Make 20 moves in slow zones.

**Requires:** News Reader

**Criteria:** `slow_zone_moves` reaches 20.

**Rewards:** +200 money

**Unlocks:** Nothing.

## Data

### Sampler (`sampler`)

Make 100 attempts on coal.

**Criteria:** `attempts:coal` reaches 100.

**Rewards:** function `submit_estimate`; example `05_probability_lab`

**Unlocks:** function `submit_estimate`; example `05_probability_lab`

### Calibrated (`calibrated`)

Submit a good estimate.

**Requires:** Sampler

**Criteria:** `good_estimates` reaches 1.

**Rewards:** +250 money

**Unlocks:** Nothing.

### Well Calibrated (`well_calibrated`)

Submit four good estimates.

**Requires:** Calibrated

**Criteria:** `good_estimates` reaches 4.

**Rewards:** +1000 money

**Unlocks:** Nothing.

### Law of Large Numbers (`big_numbers`)

Make 2000 mining attempts.

**Requires:** Sampler

**Criteria:** `attempts:any` reaches 2000.

**Rewards:** +400 money

**Unlocks:** Nothing.

## Engineering

### Out of Juice (`out_of_juice`)

Run out of energy while trying to act.

**Criteria:** `fail:low_energy` reaches 1.

**Rewards:** function `battery`; function `charge`; function `energy_cost`; upgrade `battery`

**Unlocks:** function `battery`; function `charge`; function `energy_cost`; upgrade `battery`

### Power User (`power_user`)

Spend 5000 energy.

**Requires:** Out of Juice

**Criteria:** `energy_used` reaches 5000.

**Rewards:** module `json`; example `17_energy_budget`

**Unlocks:** module `json`; example `17_energy_budget`

### Plugged In (`first_charge`)

Charge your battery five times.

**Requires:** Out of Juice

**Criteria:** `charges` reaches 5.

**Rewards:** upgrade `charger`

**Unlocks:** upgrade `charger`

### Call a Tow (`rescued`)

Get rescued after running out of energy.

**Requires:** Out of Juice

**Criteria:** `rescues` reaches 1.

**Rewards:** +100 money

**Unlocks:** Nothing.

### Efficiency Expert (`efficiency_expert`)

Check the energy cost of an action 50 times.

**Requires:** Power User

**Criteria:** `api:energy_cost` reaches 50.

**Rewards:** example `21_night_shift`

**Unlocks:** example `21_night_shift`

### Traffic Jam (`traffic_jam`)

Wait 50 ticks in the dock queue.

**Criteria:** `dock_wait_ticks` reaches 50.

**Rewards:** function `dock_free`; function `dock_rate`; upgrade `dock`

**Unlocks:** function `dock_free`; function `dock_rate`; upgrade `dock`

### Dock Master (`dock_master`)

Have the dock serve 2000 units.

**Requires:** Traffic Jam

**Criteria:** `dock_units` reaches 2000.

**Rewards:** example `20_dock_etiquette`; +500 money

**Unlocks:** example `20_dock_etiquette`

## Depths

### Deep Ambition (`deep_ambition`)

Earn 8000 money from selling ore.

**Criteria:** `money_earned` reaches 8000.

**Rewards:** function `layer`; function `layers`; function `descend`; function `ascend`; upgrade `shaft`

**Unlocks:** function `layer`; function `layers`; function `descend`; function `ascend`; upgrade `shaft`

### First Descent (`first_descent`)

Reach the first underground layer.

**Requires:** Deep Ambition

**Criteria:** `max_layer` reaches 1.

**Rewards:** example `18_go_deep`; +300 money

**Unlocks:** example `18_go_deep`

### Gallery Veteran (`galleries_veteran`)

Mine 100 units on layer 1.

**Requires:** First Descent

**Criteria:** `mined_layer:1` reaches 100.

**Rewards:** module `copy`; +500 money

**Unlocks:** module `copy`

### Feel the Heat (`feel_the_heat`)

Reach the deep level.

**Requires:** First Descent

**Criteria:** `max_layer` reaches 2.

**Rewards:** function `temperature`; function `cool`; function `climate`; upgrade `cooling`; upgrade `ventilation`

**Unlocks:** function `temperature`; function `cool`; function `climate`; upgrade `cooling`; upgrade `ventilation`

### Cool Head (`cool_head`)

Reach a temperature of 80 without overheating.

**Requires:** Feel the Heat

**Criteria:** `peak_temp` reaches 80.

**Rewards:** example `19_climate_watch`

**Unlocks:** example `19_climate_watch`

### Meltdown (`meltdown`)

Overheat a miner.

**Requires:** Feel the Heat

**Criteria:** `overheats` reaches 1.

**Rewards:** +150 money

**Unlocks:** Nothing.

### Deep Miner (`deep_miner`)

Mine 200 units on layer 2.

**Requires:** Feel the Heat

**Criteria:** `mined_layer:2` reaches 200.

**Rewards:** +1500 money

**Unlocks:** Nothing.

### Fresh Air (`fresh_air`)

Have three miners in hot layers at once.

**Requires:** Feel the Heat

**Criteria:** `peak_deep_miners` reaches 3.

**Rewards:** example `23_vent_manager`

**Unlocks:** example `23_vent_manager`

### Into the Abyss (`abyss_gazer`)

Reach the abyssal rock layer.

**Requires:** Deep Miner

**Criteria:** `max_layer` reaches 3.

**Rewards:** example `22_layer_prospector`

**Unlocks:** example `22_layer_prospector`

### Abyssal Haul (`abyssal_haul`)

Mine 100 units on layer 3.

**Requires:** Into the Abyss

**Criteria:** `mined_layer:3` reaches 100.

**Rewards:** example `24_full_automation`; +5000 money

**Unlocks:** example `24_full_automation`

## Collection

### First Entry (`first_entry`)

Discover your first Journal entry.

**Criteria:** `codex_entries` reaches 1.

**Rewards:** skin `lantern_bot`

**Unlocks:** skin `lantern_bot`

### Rock Collector (`rock_collector`)

Discover all seven ores in the Journal.

**Requires:** First Entry

**Criteria:** `codex:ores` reaches 7.

**Rewards:** skin `moss_bot`

**Unlocks:** skin `moss_bot`

### Bar Collector (`bar_collector`)

Discover all six refined products.

**Requires:** First Entry

**Criteria:** `codex:products` reaches 6.

**Rewards:** +1000 money

**Unlocks:** Nothing.

### Biome Tourist (`biome_tourist`)

Discover all six biomes.

**Requires:** First Entry

**Criteria:** `codex:biomes` reaches 6.

**Rewards:** skin `night_owl`

**Unlocks:** skin `night_owl`

### Four Floors Down (`four_floors_down`)

Discover all four layers.

**Requires:** Biome Tourist

**Criteria:** `codex:layers` reaches 4.

**Rewards:** skin `golden_hour`

**Unlocks:** skin `golden_hour`

### Event Witness (`event_witness`)

See three different world events.

**Requires:** First Entry

**Criteria:** `codex:events` reaches 3.

**Rewards:** +500 money

**Unlocks:** Nothing.

### Lucky Day (`lucky_day`)

Mine 25 units of gold or ruby.

**Requires:** Rock Collector

**Criteria:** `rare_finds` reaches 25.

**Rewards:** +2000 money

**Unlocks:** Nothing.

### Codex Complete (`codex_complete`)

Discover 25 Journal entries.

**Requires:** Rock Collector

**Criteria:** `codex_entries` reaches 25.

**Rewards:** +10000 money

**Unlocks:** Nothing.

### Cozy Hour (`cozy_hour`)

Play for one cozy hour.

**Criteria:** `ticks_played` reaches 36000.

**Rewards:** +500 money

**Unlocks:** Nothing.

### Rainy Day (`rainy_day`)

See rain on the surface.

**Requires:** Cozy Hour

**Criteria:** `rain_seen` reaches 1.

**Rewards:** +300 money

**Unlocks:** Nothing.
