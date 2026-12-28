from deck import Deck
from action import Action, ActionType
from player import PlayerStates
class PokerEngine():
    def __init__(self,players,small_blind,big_blind):
        self.players = players
        self.deck = Deck()
        self.pot = 0
        self.small_blind_position=None
        self.big_blind_position=None
        self.dealer_position = 0
        self.small_blind = small_blind
        self.big_blind = big_blind
        self.community_cards=[]
        self.players_to_act = []
        self.last_raise_size = big_blind
        self.action_history=[]
        self.street = "preflop" 
        self.hand_number = 0
        self.previous_history = []

    def build_snapshot(self ,player):
        data_dict = {}
        for seat, p in enumerate(self.players):
            data_dict[p.name] = {"name": p.name,"chips": p.chips,"current_bet": p.current_bet,"state": p.state, "position": seat}
        snapshot = {"seat": self.players.index(player),"hand" : list(player.hand) , "community_cards" : list(self.community_cards) , "pot_size" : self.pot , "dealer_position" : self.dealer_position , "big_blind_position" : self.big_blind_position , "small_blind_position" : self.small_blind_position,"big_blind": self.big_blind, "highest_bet" : self.get_current_highest_bet() , "min_raise": self.last_raise_size, "players_data": data_dict , "action_history": [dict(e) for e in self.action_history] ,"to_call" : self.get_current_highest_bet() - player.current_bet,"legal_actions": self.get_legal_actions(player),"street": self.street, "hand_number": self.hand_number, "previous_history": [dict(e) for e in self.previous_history] }
        return snapshot

    def start_hand(self):
        self.deck=Deck()
        self.deck.shuffle()
        self.community_cards=[]
        self.pot=0
        self.last_raise_size = self.big_blind
        non_out =[]
        for player in self.players:
            player.clear_hand()
            if player.chips == 0:
                player.state= PlayerStates.OUT
            if player.state != PlayerStates.OUT:
                non_out.append(player)
        if len(non_out) < 2:
            raise ValueError("Need at least 2 players with chips to start a hand")
        self.hand_number  += 1
        self.previous_history = self.action_history
        self.get_blind_positions()

        self.deal_hole_cards()
        self.post_blinds()
        self.action_history = []
        self.get_players_to_act()
        self.street = "preflop"
        

    def deal_hole_cards(self):
        for i in range(2):
            for player in self.players:
                if player.state !=PlayerStates.OUT:
                    player.receive_card(self.deck.deal_card())
    def next_active_seat(self,start):
        for _ in range(1,len(self.players) + 1):
            seat = (start + _) % len(self.players)        
            if self.players[seat].state != PlayerStates.OUT:
                return seat
        raise ValueError("No Active Players")
            
    def get_blind_positions(self):
        self.small_blind_position = self.next_active_seat(self.dealer_position)
        self.big_blind_position = self.next_active_seat(self.small_blind_position)
        return self.small_blind_position,self.big_blind_position

    def post_blinds(self):
        small_player = self.players[self.small_blind_position]
        big_player   = self.players[self.big_blind_position]
        if small_player.chips > self.small_blind:
            small_player.chips -= self.small_blind
            small_player.current_bet += self.small_blind
            small_player.total_contribution += self.small_blind
            self.pot += self.small_blind
            small_player.state = PlayerStates.ACTIVE
        else:
            small_player.current_bet += small_player.chips
            small_player.total_contribution += small_player.chips
            self.pot += small_player.chips
            small_player.chips = 0
            small_player.state = PlayerStates.ALL_IN
        if big_player.chips > self.big_blind:
            big_player.chips -= self.big_blind
            big_player.current_bet += self.big_blind
            big_player.total_contribution += self.big_blind
            self.pot += self.big_blind
            big_player.state = PlayerStates.ACTIVE
        else:
            big_player.current_bet += big_player.chips
            big_player.total_contribution += big_player.chips
            self.pot += big_player.chips
            big_player.chips = 0
            big_player.state = PlayerStates.ALL_IN      

        self.current_player_position=(self.big_blind_position + 1)% len(self.players)
   
    def get_players_to_act(self):
        self.players_to_act = []
        for i in range(len(self.players)):
            position = (self.current_player_position + i) % len(self.players)
            player = self.players[position]
            if player.state == PlayerStates.ACTIVE:
                self.players_to_act.append(player)

    def reset_players_to_act_after_bet(self, player):
        raiser_position = self.players.index(player)
        start = raiser_position + 1
        self.players_to_act = []
        for i in range(len(self.players)):
            position = (start + i) % len(self.players)
            player1 = self.players[position]

            if player1.state == PlayerStates.ACTIVE and player1 != player:
                self.players_to_act.append(player1)
    def get_current_highest_bet(self):
        return max(p.current_bet for p in self.players)

    def call(self,player):
        call_amount= self.get_current_highest_bet() - player.current_bet
        if call_amount > 0 and player.chips > call_amount:
            player.chips = player.chips - call_amount
            player.current_bet += call_amount
            player.total_contribution += call_amount
            self.pot += call_amount 
            player.state=PlayerStates.ACTIVE
        elif call_amount > 0 and player.chips <= call_amount :
            player.total_contribution += player.chips
            player.current_bet += player.chips
            self.pot += player.chips
            player.chips = 0
            player.state=PlayerStates.ALL_IN
        self.remove_player_from_action(player)

    def fold(self,player):
        player.state=PlayerStates.OUT
        self.remove_player_from_action(player)

    def bet(self, player, amount):
        if self.get_current_highest_bet() > 0:
            raise ValueError("Cant place a bet now!")
        if amount <= 0:
            raise ValueError("Enter a valid bet")
        if amount > player.chips:
            raise ValueError("Illegal action,not enough chips")
        if amount < self.big_blind and amount != player.chips:
            raise ValueError("Stakes too low!")
        player.chips -= amount
        player.current_bet += amount
        player.total_contribution += amount
        self.pot += amount
        if amount >= self.big_blind:
            self.last_raise_size = amount
        if player.chips == 0:
            player.state = PlayerStates.ALL_IN
        self.remove_player_from_action(player)
        self.reset_players_to_act_after_bet(player)
    def players_in_hand(self):
        in_hand = []
        for player in self.players:
            if player.state != PlayerStates.OUT:
                in_hand.append(player)
        return in_hand


    def is_hand_over_early(self):
        return len(self.players_in_hand()) == 1

    
    def start_betting_round(self):
        for p in self.players:
            p.current_bet = 0
        start = (self.dealer_position + 1) % len(self.players)
        ordered_players = self.players[start:] + self.players[:start]        
        self.players_to_act = [p for p in ordered_players if p.state == PlayerStates.ACTIVE]
        self.last_raise_size = self.big_blind


    def deal_community(self, n):
        self.deck.deal_card()
        for _ in range(n):
            self.community_cards.append(self.deck.deal_card())

    def raise_by(self, player, raise_by):
        highest_bet = self.get_current_highest_bet()
        amount_to_add = (highest_bet - player.current_bet) + raise_by
        if amount_to_add > player.chips:
            raise ValueError("Not enough chips")
        is_all_in = (amount_to_add == player.chips)
        if not is_all_in and raise_by < self.last_raise_size:
            raise ValueError("Raise is smaller than the minimum raise")

        player.chips -= amount_to_add
        player.current_bet += amount_to_add
        player.total_contribution += amount_to_add
        self.pot += amount_to_add
        player.state = PlayerStates.ALL_IN if player.chips == 0 else PlayerStates.ACTIVE

        if raise_by >= self.last_raise_size:
            self.last_raise_size = raise_by
        self.remove_player_from_action(player)
        self.reset_players_to_act_after_bet(player)

    
    def handle_all_in(self , player):
        call_amount = self.get_current_highest_bet() - player.current_bet
        if player.chips <= call_amount:
            self.call(player)
        elif self.get_current_highest_bet() == 0:
            self.bet(player, player.chips)
        else:
            self.raise_by(player , player.chips-call_amount)

    def check(self,player):
        if self.get_current_highest_bet() > player.current_bet:
            raise ValueError("Cannot check: player must match the current highest bet")
        else:
            self.remove_player_from_action(player)

    def get_legal_actions(self, player):
        allowed = []
        highest = self.get_current_highest_bet()
        to_call = highest - player.current_bet
        max_raise = max(player.chips - to_call, 0)
        my_turn = bool(self.players_to_act) and player is self.players_to_act[0]
        if my_turn and player.chips > 0 and player.state == PlayerStates.ACTIVE:
            if highest == 0:
                allowed.append(ActionType.CHECK)
                allowed.append(ActionType.ALL_IN)
                if player.chips >= self.big_blind:
                    allowed.append(ActionType.BET)
            elif to_call == 0:
                allowed.append(ActionType.CHECK)
                allowed.append(ActionType.ALL_IN)
                if max_raise >= self.last_raise_size:
                    allowed.append(ActionType.RAISE)
            else:
                allowed.append(ActionType.FOLD)
                allowed.append(ActionType.CALL)
                if max_raise >= self.last_raise_size:
                    allowed.append(ActionType.RAISE)
                if player.chips > to_call:
                    allowed.append(ActionType.ALL_IN)
        return {
            "to_call": to_call,
            "max_raise": max_raise,
            "min_raise": self.last_raise_size,
            "action_list": allowed,
            "min_bet": self.big_blind,
            "max_bet": player.chips,
        }
    def apply_action(self, player, action):
        if not isinstance(action, Action):
            raise ValueError("Not an Action!")
        if not self.players_to_act or player != self.players_to_act[0]:
            raise ValueError("Not your turn!")

        action_type = action.action_type
        amount = action.amount
        bet_before = player.current_bet
        to_call_before = self.get_current_highest_bet() - player.current_bet
        pot_before = self.pot   
        if action_type == ActionType.FOLD:
            self.fold(player)
        elif action_type == ActionType.CHECK:
            self.check(player)
        elif action_type == ActionType.CALL:
            self.call(player)
        elif action_type == ActionType.BET:
            if amount is None or amount <= 0:
                raise ValueError("Bet needs a positive amount")
            self.bet(player, amount)
        elif action_type == ActionType.RAISE:
            if amount is None or amount <= 0:
                raise ValueError("Raise needs a positive amount")
            self.raise_by(player, amount)
        elif action_type == ActionType.ALL_IN:
            self.handle_all_in(player)
        else:
            raise ValueError(f"Unknown action type: {action_type}")

        entry = {
            "player": player.name,
            "action": action_type,
            "chips_committed": player.current_bet - bet_before,
            "bet_to": player.current_bet,
            "street": self.street,
            "to_call": to_call_before,
            "pot": pot_before
        }
        self.action_history.append(entry)
        return entry
        
    def award_pot(self, winners):
        if len(winners) == 0:
            raise ValueError("No winners given")
        if len(set(winners)) != len(winners):
            raise ValueError("Duplicate winner")

        n = len(self.players)
        ordered = sorted(winners,key=lambda w: (self.players.index(w) - self.dealer_position - 1) % n)
        share, remainder = divmod(self.pot, len(ordered))
        payouts = {}
        for i, p in enumerate(ordered):
            won = share + (1 if i < remainder else 0)
            p.chips += won
            payouts[p.name] = won

        self.pot = 0
        return payouts

    def remove_player_from_action(self,player):
        self.players_to_act.remove(player)


    def finish_hand(self):
        self.dealer_position = (self.dealer_position + 1)%len(self.players)