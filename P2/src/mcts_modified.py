
from mcts_node import MCTSNode
from p2_t3 import Board
from random import choice
from math import sqrt, log

num_nodes = 1000
explore_faction = 2.

def traverse_nodes(node: MCTSNode, board: Board, state, bot_identity: int):
    """ Traverses the tree until the end criterion are met.
    e.g. find the best expandable node (node with untried action) if it exist,
    or else a terminal node

    Args:
        node:       A tree node from which the search is traversing.
        board:      The game setup.
        state:      The state of the game.
        identity:   The bot's identity, either 1 or 2

    Returns:
        node: A node from which the next stage of the search can proceed.
        state: The state associated with that node

    """

    while True:
        # Check if game is complete
        if board.is_ended(state):
            return node, state
        
        # Expand node 
        if node.untried_actions:
            return node, state
        
        # Select best child using UCB
        best_action = None
        best_child = None
        best_value = float("-inf")

        # If next mode is by opponent
        # If the current player is not the bot then its the opponents
        is_opponent = (board.current_player(state) != bot_identity)

        for action, child in node.child_nodes.items():
            value = ucb(child, is_opponent)

            if value > best_value:
                best_value = value
                best_child = child
                best_action = action

        # Go to next selected child
        state = board.next_state(state, best_action)
        node = best_child

        
def expand_leaf(node: MCTSNode, board: Board, state):
    """ Adds a new leaf to the tree by creating a new child node for the given node (if it is non-terminal).

    Args:
        node:   The node for which a child will be added.
        board:  The game setup.
        state:  The state of the game.

    Returns:
        node: The added child node
        state: The state associated with that node

    """
    if node.untried_actions:
        action = choice(node.untried_actions)
        new_state = board.next_state(state, action)
        new_child = MCTSNode(parent = node, parent_action = action, action_list = board.legal_actions(new_state))
        node.child_nodes[action] = new_child
        node.untried_actions.remove(action)
        return new_child, new_state
    return node, state


def rollout(board: Board, state):
    """ Given the state of the game, the rollout plays out the remainder randomly.

    Args:
        board:  The game setup.
        state:  The state of the game.
    
    Returns:
        state: The terminal game state

    """
    while not board.is_ended(state):
        action = choice(board.legal_actions(state))
        state = board.next_state(state, action)
    return state

def heuristic_rollout(board: Board, state):
    corners = {(0, 0), (0, 2), (2, 0), (2, 2)}

    while not board.is_ended(state):
        current_player = board.current_player(state)
        player_board_index = 17 + current_player
        legal_actions = board.legal_actions(state)

        best_action = None
        best_score = float('-inf')

        for action in legal_actions:
            R, C, r, c = action

            next_state = board.next_state(state, action)

            score = 0

            # Large board win
            large_board = next_state[player_board_index]
            if any(large_board & win == win for win in board.wins):
                score += 1000

            # Small board win
            small_board_index = 2 * (3 * R + C) + (current_player - 1)
            small_board = next_state[small_board_index]
            if any(small_board & win == win for win in board.wins):
                score += 50

            # Block opponent win
            opp_player = 3 - current_player
            opp_small_board_index = 2 * (3 * R + C) + (opp_player - 1)
            opp_small_board = next_state[opp_small_board_index]
            if any(opp_small_board & win == win for win in board.wins):
                score += 30

            # Center > corners
            if (r, c) == (1, 1):
                score += 10
            elif (r, c) in corners:
                score += 5

            if score > best_score:
                best_score = score
                best_action = action

        state = board.next_state(state, best_action)

    return state


def backpropagate(node: MCTSNode|None, won: bool):
    """ Navigates the tree from a leaf node to the root, updating the win and visit count of each node along the path.

    Args:
        node:   A leaf node.
        won:    An indicator of whether the bot won or lost the game.

    """
    if node is None:
        return
    
    node.visits += 1

    if won:
        node.wins += 1

    backpropagate(node.parent, won)
    

def ucb(node: MCTSNode, is_opponent: bool):
    """ Calcualtes the UCB value for the given node from the perspective of the bot

    Args:
        node:   A node.
        is_opponent: A boolean indicating whether or not the last action was performed by the MCTS bot
    Returns:
        The value of the UCB function for the given node
    """
    # exploit = child node wins / child node visits
    # c = exploriation factor, 2
    # square root of (log(total number of visits) / child node of visits)
    value = 0
    exploration = (node.wins / node.visits) if node.visits > 0 else 0
    exploitation = explore_faction * sqrt(log(node.parent.visits) / node.visits) if node.visits > 0 else 0
    value = exploration + exploitation if not is_opponent else (1 - exploration) + exploitation 
    return value

def get_best_action(root_node: MCTSNode):
    """ Selects the best action from the root node in the MCTS tree

    Args:
        root_node:   The root node
    Returns:
        action: The best action from the root node
    
    """
    most_visits = -1
    best_action = None
    for action, child in root_node.child_nodes.items():
        if child.visits > most_visits:
            most_visits = child.visits
            best_action = action
    return best_action

def is_win(board: Board, state, identity_of_bot: int):
    # checks if state is a win state for identity_of_bot
    outcome = board.points_values(state)
    assert outcome is not None, "is_win was called on a non-terminal state"
    return outcome[identity_of_bot] == 1

def think(board: Board, current_state):
    """ Performs MCTS by sampling games and calling the appropriate functions to construct the game tree.

    Args:
        board:  The game setup.
        current_state:  The current state of the game.

    Returns:    The action to be taken from the current state

    """
    bot_identity = board.current_player(current_state) # 1 or 2
    root_node = MCTSNode(parent=None, parent_action=None, action_list=board.legal_actions(current_state))

    for _ in range(num_nodes):
        state = current_state
        node = root_node

        # Do MCTS - This is all you!
        
        node, state = traverse_nodes(node, board, state, bot_identity)
        node, state = expand_leaf(node, board, state)
        rollout_state = heuristic_rollout(board, state)
        won = is_win(board, rollout_state, bot_identity)
        backpropagate(node, won)

    # Return an action, typically the most frequently used action (from the root) or the action with the best
    # estimated win rate.
    best_action = get_best_action(root_node)
    
    print(f"Action chosen: {best_action}")
    return best_action
