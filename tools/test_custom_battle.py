"""Validate local room seats using the production data adapter."""
import ast
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock
import unittest

SOURCE = Path(__file__).resolve().parents[1]/'runtime/offline_custom_battle.py'
tree = ast.parse(SOURCE.read_text(encoding='utf8'))
tree.body = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'CustomBattle']


class RoomTests(unittest.TestCase):
    def setUp(self):
        self.names = [s.encode('gbk') for s in ('初级电脑', '中级电脑', '高级电脑')]
        scope = {'AI_NAME':self.names}
        exec(compile(tree, str(SOURCE), 'exec'), scope)
        self.room = scope['CustomBattle'].__new__(scope['CustomBattle'])
        self.room.members = {(1,0):(self.room.PLAYER, b'player', 0,1,3,0,0,False,0,0,8001,0)}
        self.room.stage = NS(part_player=NS(cells=[NS(camp=c,pos=p) for c in (1,2) for p in range(5)],
                                              ai_menu=NS(visible=True)))
        self.room.refresh = Mock()
        self.room.player_info = lambda camp,pos:(self.room.PLAYER,b'player',pos,camp,3,0,0,False,0,0,8001,0)

    def test_add_preserves_owner_and_checks_seat_bounds(self):
        self.room.add(1,0,2)
        self.room.add(3,0,0)
        self.assertEqual(len(self.room.members),1)
        self.assertEqual(self.room.members[(1,0)][0],self.room.PLAYER)

    def test_individual_difficulty_matches_native_isai_contract(self):
        self.room.add(2,3,2)
        bot = self.room.members[(2,3)]
        self.assertEqual(bot[1],self.names[2])
        self.assertEqual(bot[7],3)
        self.assertEqual(bot[8],2)

    def test_fill_preserves_existing_seat_and_difficulty(self):
        self.room.add(1,1,0)
        self.room.fill_selected(NS(select_text=self.names[1]))
        self.assertEqual(len(self.room.members),10)
        self.assertEqual(self.room.members[(1,1)][7],1)
        self.assertEqual(self.room.members[(2,4)][7],2)

    def test_swap_camps_preserves_bot_and_its_coordinates(self):
        self.room.add(2,3,2)
        self.room.move_player(2,3)
        self.assertEqual(self.room.members[(2,3)][0],self.room.PLAYER)
        self.assertEqual(self.room.members[(1,0)][2:4],(0,1))

    def test_clear_and_remove_never_remove_owner(self):
        self.room.fill_selected(NS(select_text=self.names[0]))
        self.room.remove(1,0)
        self.assertEqual(len(self.room.members),10)
        self.room.clear_bots()
        self.assertEqual(list(self.room.members),[(1,0)])

    def test_reusing_a_seat_after_swapping_never_duplicates_a_bot_id(self):
        self.room.add(2,3,2)
        self.room.move_player(2,3)
        self.room.move_player(2,4)
        self.room.add(2,3,0)
        identifiers = [info[0] for info in self.room.members.values()]
        self.assertEqual(len(identifiers),len(set(identifiers)))


if __name__ == '__main__':
    unittest.main()
