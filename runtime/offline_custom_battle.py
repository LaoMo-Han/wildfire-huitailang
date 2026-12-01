# -*- coding: utf-8 -*-
"""Local data adapter for the original custom-room screens."""
import BigWorld
from guis import factory, xnui, guiManager
from guis.city.CustomizeBattle import CustomizeBattleEntry, RoomCreatePanel, RoomListPanel
from guis.city.room.StagePhase import StagePhase, AI_NAME
from common_data import sphere_mode_data


class LocalCreate(RoomCreatePanel):
    def __init__(self, parent, owner):
        self.owner = owner
        RoomCreatePanel.__init__(self, parent)
        self.edit_name.text = owner.room_name

    def init_map_data(self):
        self.map_data_dict = dict((number, modes) for number, modes in sphere_mode_data.data.items())
        self.map_selected = 5
        self.use_develop_map = False

    def on_btn_creat_click(self, sender):
        self.owner.create(self)


class LocalEntry(CustomizeBattleEntry):
    def __init__(self, owner):
        self.owner = owner
        self.is_solo_mode = False
        factory.CustomizeBattleEntry.__init__(self)
        self.room_list = RoomListPanel(self.con_roomlist, self)
        self.room_list.refresh_query = lambda: None
        self.room_list.update_list_timer = lambda: None
        self.room_create = LocalCreate(self.con_creat, owner)
        self.btn_next_page.visible = False
        self.img_new.visible = False
        self.lb_solo.visible = False
        self.visible = False

    def set_visible_immediately(self, value):
        pass

    def set_visible(self, value):
        factory.CustomizeBattleEntry.set_visible(self, value)
        if hasattr(self, 'room_create'):
            self.on_btn_roomlist_click(None)

    def on_btn_creat_click(self, sender):
        self.room_list.visible = False
        self.room_create.visible = True
        self.con_search.visible = False
        self.btn_creat.set_lock_state(3)
        self.btn_roomlist.set_lock_state(-1)

    def on_btn_roomlist_click(self, sender):
        self.room_create.visible = False
        self.room_list.visible = True
        self.room_list.set_mode(False)
        self.con_search.visible = False
        self.btn_roomlist.set_lock_state(3)
        self.btn_creat.set_lock_state(-1)

    def on_btn_prev_page_click(self, sender):
        self.owner.close()


class LocalStage(StagePhase):
    def __init__(self, owner):
        self.owner = owner
        StagePhase.__init__(self)
        self.part_menu.begin_btn.event_click = lambda sender: owner.start()
        self.part_player_nml.ai_menu.event_item_selected = owner.fill_selected
        self.part_player_nml.btn_clearai.event_click = lambda sender: owner.clear_bots()
        self.part_player_nml.invite_btn.visible = False
        self.part_info.pick_mode_list.event_select_changed = lambda sender: None
        self.part_info.passwd_btn.visible = False
        self.visible = False

    def set_visible(self, value):
        xnui.XDialog.set_visible(self, value)
        if hasattr(self, 'part_info'):
            self.part_info.visible = value
            self.part_player_nml.visible = value
            self.part_player_solo.visible = False
            self.part_player_bounty_solo.visible = False
            self.part_menu.visible = value
            self.part_exit.visible = False

    def is_master(self, uuid=None):
        return uuid is None or uuid == self.owner.PLAYER

    def is_observer(self, uuid=None):
        return False


class CustomBattle(object):
    PLAYER = 'offline-room-player'

    def __init__(self, runtime):
        self.runtime = runtime
        self.entry = None
        self.stage = None
        self.members = {}
        self.active = False
        self.space_no = 5
        self.mode = 101
        self.room_name = u'\u672c\u5730\u81ea\u5b9a\u4e49\u623f\u95f4'.encode('gbk')
        self.errors = {}
        self.navigation = next(part for part in runtime.hall.parts.values() if hasattr(part, 'btn_back'))
        self.saved_back = self.navigation.btn_back.event_click

    @property
    def visible(self):
        return bool(self.entry is not None and self.entry.visible or self.stage is not None and self.stage.visible)

    def guard(self, action):
        return self.runtime.practice.guard('custom_room', action)

    def open(self):
        if self.runtime.practice.active or self.runtime.practice.loading:
            return
        if self.visible:
            self.close()
            return
        page = self.runtime.hall.hero_page
        if page.visible:
            page.hide()
        page.hall_combat = False
        page.set_hall_ui_hidden(False)
        self.runtime.close_bag()
        self.runtime.hall.close_chat()
        if self.runtime.practice.entry is not None:
            self.runtime.practice.entry.visible = False
        if self.entry is None:
            self.entry = LocalEntry(self)
        self.entry.visible = True
        self.entry.topmostEx()
        page.sync_input_mode()
        self.runtime.write_status()

    def close(self):
        if self.entry is not None:
            self.entry.visible = False
        if self.stage is not None:
            self.stage.visible = False
        for part in self.runtime.hall.parts.values():
            part.visible = True
        self.navigation.set_main_back(False)
        self.navigation.btn_back.event_click = self.saved_back
        self.runtime.hall.hero_page.restore_hall_control()
        self.runtime.write_status()

    def create(self, panel):
        number = int(panel.map_selected)
        if number == -2:
            number = 5
        mode = panel.select_combo_dict.selected
        if mode not in sphere_mode_data.data.get(number, {}):
            mode = 101
        self.space_no, self.mode = number, mode
        self.room_name = panel.edit_name.text or self.room_name
        if self.stage is None:
            self.stage = LocalStage(self)
        self.stage.clear()
        self.stage.update_base_info(1, self.room_name, number, mode)
        self.stage.self_id = self.PLAYER
        self.stage.host_id = self.PLAYER
        self.stage.part_player = self.stage.part_player_nml
        self.stage.part_player.set_mode(True)
        self.members = {(1, 0):self.player_info(1, 0)}
        self.bind_cells()
        self.refresh()
        self.entry.visible = False
        for part in self.runtime.hall.parts.values():
            part.visible = False
        self.navigation.visible = True
        self.navigation.set_main_back(True)
        self.navigation.btn_back.event_click = lambda sender: self.close()
        self.stage.visible = True
        self.stage.topmostEx()
        self.runtime.hall.hero_page.sync_input_mode()
        self.runtime.write_status()

    def player_info(self, camp, pos):
        hero = int(BigWorld.player().hero_type)
        return (self.PLAYER, u'\u73a9\u5bb6'.encode('gbk'), pos, camp, hero, 0, 0, False, 0, 0, 8001, 0)

    def bind_cells(self):
        part = self.stage.part_player
        for cell in part.cells:
            cell.addai_btn.event_click = lambda sender, cell=cell: self.guard(lambda:self.add_cell(cell))
            cell.delai_btn.event_click = lambda sender, cell=cell: self.remove(cell.camp, cell.pos)
            cell.ai_list.event_select_changed = lambda sender, cell=cell: self.guard(lambda:self.add_cell(cell))
            cell.event_cell_click = lambda target: self.move_player(target.camp, target.pos)
            cell.event_cell_right_click = lambda target: None

    def refresh(self):
        part = self.stage.part_player
        part.clear()
        part.set_mode(True)
        self.stage.player_infos.clear()
        for info in self.members.values():
            self.stage.update_player_info(info)
        self.stage.update_master(self.PLAYER)
        part.invite_btn.visible = False
        self.stage.part_info.passwd_btn.visible = False
        self.runtime.write_status()

    def add_cell(self, cell):
        level = list(AI_NAME).index(cell.ai_list.text) if cell.ai_list.text in AI_NAME else 0
        self.add(cell.camp, cell.pos, level)

    def add(self, camp, pos, level):
        key = (int(camp), int(pos))
        if key not in [(cell.camp, cell.pos) for cell in self.stage.part_player.cells]:
            return
        if self.members.get(key, (None,))[0] == self.PLAYER:
            return
        self.members[key] = self.bot_info(key, level)
        self.refresh()

    def bot_info(self, key, level):
        if level not in (0, 1, 2):
            raise ValueError('Unknown computer difficulty')
        self.bot_serial = getattr(self, 'bot_serial', 0)+1
        return ('offline-room-bot-%d' % self.bot_serial, AI_NAME[level], key[1], key[0],
                0, 0, 0, level+1, level, 0, 8001, 0)

    def remove(self, camp, pos):
        key = (camp, pos)
        if self.members.get(key, (None,))[0] != self.PLAYER:
            self.members.pop(key, None)
        self.refresh()

    def move_player(self, camp, pos):
        key = (camp, pos)
        old = next(key for key, info in self.members.items() if info[0] == self.PLAYER)
        other = self.members.pop(key, None)
        self.members.pop(old, None)
        if other is not None and other[0] != self.PLAYER:
            values = list(other)
            values[2], values[3] = old[1], old[0]
            self.members[old] = tuple(values)
        self.members[key] = self.player_info(camp, pos)
        self.refresh()

    def fill_selected(self, sender):
        level = list(AI_NAME).index(sender.select_text)
        self.stage.part_player.ai_menu.visible = False
        for cell in self.stage.part_player.cells:
            if (cell.camp, cell.pos) not in self.members:
                key = (cell.camp, cell.pos)
                self.members[key] = self.bot_info(key, level)
        self.refresh()

    def clear_bots(self):
        self.members = dict((key, info) for key, info in self.members.items() if info[0] == self.PLAYER)
        self.refresh()

    def start(self):
        self.guard(self._start)

    def _start(self):
        from common_data import sphere_bot_config_data
        import MapConfig
        if self.active or self.runtime.practice.engaged:
            return
        if not any(info[7] for info in self.members.values()):
            from system import MsgManager
            MsgManager.show(text=u'\u8bf7\u5148\u6dfb\u52a0\u7535\u8111\u73a9\u5bb6'.encode('gbk'))
            return
        self.bot_heroes = sorted(hero for hero, number in sphere_bot_config_data.data
                                 if number == self.space_no and hero in self.runtime.hero_ids)
        if not self.bot_heroes:
            raise ValueError('This map has no local bot configuration')
        self.scene = MapConfig.SpaceDict[self.space_no]['map'].rsplit('/', 1)[-1]
        self.sphere = __import__('cdata.spheres.sphere_'+str(self.space_no), fromlist=['data']).data
        self.player_slot = next(key for key, info in self.members.items() if info[0] == self.PLAYER)
        self.bots = {}
        self.world_entities = []
        self.respawn_at = {}
        self.pad_cooldowns = {}
        self.knockouts = {1:0, 2:0}
        self.minions = {}
        self.next_waves = {}
        self.saved_camp = BigWorld.player().camp
        self.saved_sphere_no = getattr(BigWorld.player(), 'sphereNo', 0)
        self.active = True
        self.stage.visible = False
        # Let the existing arena adapter capture and restore the hall's UI.
        for part in self.runtime.hall.parts.values():
            part.visible = True
        self.runtime.practice.enter()

    def spawn_point(self, camp, pos):
        points = self.sphere.get('RelivePoints', {})
        point = points.get((camp, pos+1), points.get((camp, 1)))
        if point is None:
            raise ValueError('Map has no team spawn')
        x, y, z = point['position']
        return (x, y+0.1, z)

    def ready(self):
        practice = self.runtime.practice
        player = BigWorld.player()
        old = player.camp
        player.camp = self.player_slot[0]
        player.set_camp(old)
        player.sphereNo = self.space_no
        practice.loading = False
        practice.helper.is_active = False
        practice.arena_spawn, practice.target_spawn = practice.grounded_spawns(
            self.spawn_point(*self.player_slot), self.spawn_point(3-self.player_slot[0], 0))
        player.physics.teleport(practice.arena_spawn, (0.0, 0.0, 0.0))
        practice.last_safe_position = practice.arena_spawn
        practice.set_level(1)
        practice.set_cash(500)
        practice.no_cooldown = False
        practice.enable_cooldowns()
        practice.recover(player)
        self.install_world_info()
        self.spawn_towers()
        self.prepare_waves()
        for name in ('battle_hp', 'battle_skill', 'battle_item_dlg', 'equip_evolution_v2', 'tipkey_panel'):
            guiManager.get_ui(name).visible = True
        practice.set_map_enabled(True)
        for index, (key, info) in enumerate(sorted(self.members.items())):
            if info[7]:
                self.spawn_bot(key, index)
        self.seed_targets()
        practice.restore_control()
        self.runtime.write_status()

    def spawn_bot(self, key, index):
        from debug import DebugManager
        from common_data import sphere_bot_config_data
        practice = self.runtime.practice
        info = self.members[key]
        hero = self.bot_heroes[index % len(self.bot_heroes)]
        mode = ('low', 'mid', 'high')[info[8]]
        config = sphere_bot_config_data.data[(hero, self.space_no)]
        point = self.spawn_point(*key)
        _, point = practice.grounded_spawns(point, point)
        target = DebugManager.instance.create_combatable(key[0], 1, 'AIHero', 3000, hero, point)[0]
        self.bots[key] = target.id
        target.sphereNo = self.space_no
        self.world_info['heros'][target.id] = {'camp':key[0], 'cutype':target.CU_TYPE}
        target.roleName = info[1]
        target.top_logo.name = target.roleName
        self.bind_local_unit(target)
        for trigger in config.get(mode+'_triggers', ()):
            target.triggerSystem.install(target, trigger)
        target.startOfflineAI(0, config[mode+'_btname'])
        if target.aiCtrlr.getTag('taskType') in (None, 0):
            target.setTag('taskType', 1, isPublic=True)

    def bind_local_unit(self, entity):
        combat = self.runtime.practice.combat
        # The original match trees use the newer picker contract, also used
        # by the restored summons. Supply it from the existing local adapter.
        entity.newPickUnitsNearBy = lambda *args: combat.pick_units(entity, entity.position, *args)
        entity.newPickUnitsNearPos = lambda position, *args: combat.pick_units(entity, position, *args)
        entity.addState = lambda no, level, duration, source=0: combat.add_state(entity, no, level, duration)
        entity.removeState = entity.remove_combat_state

    def install_world_info(self):
        import Netease
        player = BigWorld.player()
        self.world_space = player.spaceID
        self.previous_world_info = Netease.sphere_infos.get(self.world_space)
        self.world_info = dict(self.previous_world_info or {})
        self.world_info.update(heros={player.id:{'camp':player.camp, 'cutype':player.CU_TYPE}},
                               towers={}, bosses={}, recast_tag={})
        Netease.sphere_infos[self.world_space] = self.world_info

    def spawn_towers(self):
        from common_data import monster_prototype_data
        for identity, config in sorted(self.sphere.get('DefenseTower', {}).items()):
            if not config.get('by_loading', False):
                continue
            detail = dict(monster_prototype_data.data[config['typ']])
            detail.update(config)
            detail.update(typInSphere=identity, sphereNo=self.space_no)
            detail['hp'] = detail.get('h_mhp', 10000)
            eid = BigWorld.createEntity('DefenseTower', BigWorld.player().spaceID, 0,
                tuple(config['position']), tuple(config['direction']), detail)
            self.world_entities.append(eid)
            tower = BigWorld.entities.get(eid)
            tower.hp = tower.mhp = detail['hp']
            tower.set_hp(0)
            tower.set_mhp(0)
            self.world_info['towers'][eid] = {'camp':config['camp'],
                'subtype':detail.get('sub_type', 0), 'no':config.get('no', 0)}

    def seed_targets(self):
        player = BigWorld.player()
        targets = [player]+[BigWorld.entities.get(eid) for eid in self.bots.values()]
        for eid in self.bots.values():
            bot = BigWorld.entities.get(eid)
            if bot is None:
                continue
            enemies = [entity for entity in targets if entity is not None and entity.camp != bot.camp and entity.hp > 0]
            if enemies:
                enemy = min(enemies, key=lambda entity:(entity.position-bot.position).lengthSquared)
                bot.hateCtrlr.doDamage(bot, enemy, 1)

    def prepare_waves(self):
        now = BigWorld.time()
        monsters = self.sphere.get('Monster', {})
        self.wave_nests = {}
        for number, config in self.sphere.get('Nest', {}).items():
            units = [(identity, amount) for identity, amount in config.get('release_map', {}).items()
                     if monsters.get(identity, {}).get('btname') in ('ctzc_shibing', 'ctzc_shibing_yc')]
            if config.get('by_loading') and units:
                self.wave_nests[number] = (config, units)
                self.next_waves[number] = now+self.sphere.get('delay_start_time', 0)+config.get('first', 1)

    def tick_waves(self, now):
        from common_data import monster_prototype_data
        for eid in list(self.minions):
            entity = BigWorld.entities.get(eid)
            if entity is None or entity.hp <= 0:
                self.minions.pop(eid, None)
                if entity is not None:
                    BigWorld.destroyEntity(eid)
        for number, (nest, units) in self.wave_nests.items():
            if now < self.next_waves[number]:
                continue
            self.next_waves[number] = now+max(1.0, nest.get('interval', 18))
            alive = sum(1 for origin in self.minions.values() if origin == number)
            available = max(0, nest.get('max_alive', 20)-alive)
            for identity, amount in units:
                config = self.sphere['Monster'][identity]
                for unused in range(min(int(amount), available)):
                    detail = dict(monster_prototype_data.data[config['typ']])
                    detail.update(config)
                    detail.update(typInSphere=identity, sphereNo=self.space_no)
                    detail['hp'] = detail.get('h_mhp', 1000)
                    eid = BigWorld.createEntity('Monster', BigWorld.player().spaceID, 0,
                        tuple(config['position']), tuple(config['direction']), detail)
                    self.minions[eid] = number
                    entity = BigWorld.entities.get(eid)
                    entity.hp = entity.mhp = detail['hp']
                    entity.set_mhp(0)
                    entity.set_hp(0)
                    entity.model.position = config['position']
                    entity.model.bh.bh_pos = config['position']
                    entity.switch_filter('free')
                    self.bind_local_unit(entity)
                    entity.startOfflineAI(config.get('ai_mode', 0), config['btname'])
                    available -= 1

    def tick(self):
        if not self.active:
            return
        now = BigWorld.time()
        self.tick_waves(now)
        for index, (key, info) in enumerate(sorted(self.members.items())):
            if not info[7]:
                continue
            target = BigWorld.entities.get(self.bots.get(key)) if self.bots.get(key) is not None else None
            if target is not None and target.hp <= 0:
                self.world_info['heros'].pop(target.id, None)
                BigWorld.destroyEntity(target.id)
                self.bots.pop(key, None)
                self.respawn_at[key] = now+5.0
                self.knockouts[3-key[0]] += 1
                self.runtime.write_status()
            elif target is None and self.respawn_at.get(key, now+1) <= now:
                self.spawn_bot(key, index)
                self.respawn_at.pop(key, None)
        player = BigWorld.player()
        if player.hp <= 0:
            self.knockouts[3-player.camp] += 1
            self.runtime.practice.recover(player)
            player.physics.teleport(self.runtime.practice.arena_spawn, (0.0, 0.0, 0.0))
            self.runtime.write_status()
        self.tick_catapults(now)
        self.seed_targets()

    def tick_catapults(self, now):
        # These pads connect the elevated bases to the navigable battlefield.
        # Their original client trigger sends a missing cell.use RPC; apply the
        # map's own destination through the existing client teleport handler.
        import Math
        units = [BigWorld.player()]+[BigWorld.entities.get(eid) for eid in self.bots.values()]
        for unit in units:
            if unit is None or unit.hp <= 0 or self.pad_cooldowns.get(unit.id, 0) > now:
                continue
            for config in self.sphere.get('Catapult', {}).values():
                if not config.get('by_loading') or config.get('camp') != unit.camp:
                    continue
                position = Math.Vector3(config['position'])
                if (unit.position-position).lengthSquared > float(config.get('triggerRange', 2))**2:
                    continue
                unit.on_server_teleport(Math.Vector3(config['targetPos']))
                self.pad_cooldowns[unit.id] = now+max(1.0, config.get('use_count_down', 1.0))
                break

    def clear_entities(self):
        for eid in getattr(self, 'bots', {}).values():
            if BigWorld.entities.get(eid) is not None:
                BigWorld.destroyEntity(eid)
        self.bots = {}
        for eid in getattr(self, 'world_entities', []):
            if BigWorld.entities.get(eid) is not None:
                BigWorld.destroyEntity(eid)
        self.world_entities = []
        getattr(self, 'respawn_at', {}).clear()
        for eid in getattr(self, 'minions', {}):
            if BigWorld.entities.get(eid) is not None:
                BigWorld.destroyEntity(eid)
        self.minions = {}
        self.next_waves = {}
        import Netease
        space = getattr(self, 'world_space', None)
        if Netease.sphere_infos.get(space) is getattr(self, 'world_info', None):
            if getattr(self, 'previous_world_info', None) is not None:
                Netease.sphere_infos[space] = self.previous_world_info
            else:
                Netease.sphere_infos.pop(space, None)

    def finish(self):
        if self.active:
            self.clear_entities()
            player = BigWorld.player()
            old = player.camp
            player.camp = self.saved_camp
            player.set_camp(old)
            player.sphereNo = self.saved_sphere_no
            self.navigation.set_main_back(False)
            self.navigation.btn_back.event_click = self.saved_back
            self.active = False

    def status(self):
        return {'visible':self.visible, 'active':self.active, 'space_no':self.space_no,
                'mode':self.mode, 'members':[
                    dict(uuid=info[0], name=info[1].decode('gbk') if hasattr(info[1], 'decode') else info[1],
                         pos=key[1], camp=key[0], ai=info[7], difficulty=info[8])
                    for key, info in sorted(self.members.items())],
                'bots':[dict(camp=key[0], pos=key[1], id=eid,
                             hp=getattr(BigWorld.entities.get(eid), 'hp', None),
                             position=list(BigWorld.entities[eid].position) if BigWorld.entities.get(eid) is not None else None,
                             task=repr(BigWorld.entities[eid].aiCtrlr.getTag('taskType')) if BigWorld.entities.get(eid) is not None else None,
                             ai=bool(getattr(BigWorld.entities.get(eid), 'is_client_ai', False)))
                        for key, eid in getattr(self, 'bots', {}).items()],
                'world_entity_count':len(getattr(self, 'world_entities', [])),
                'minion_count':len(getattr(self, 'minions', {}))}


def install(runtime):
    return CustomBattle(runtime)
