# chess_ai_improved_with_hint.py
import pygame
import chess
import math
from collections import namedtuple

# --- Налаштування ---
WIDTH, HEIGHT = 640, 640
SQ_SIZE = WIDTH // 8
FPS = 30

# Кольори
WHITE = (235, 236, 208)
BLACK = (119, 149, 86)
HINT_COLOR = (255, 0, 0, 120)  # червоний для підсвітки

UNICODE_PIECES = {
    "P": "♙", "N": "♘", "B": "♗", "R": "♖", "Q": "♕", "K": "♔",
    "p": "♟", "n": "♞", "b": "♝", "r": "♜", "q": "♛", "k": "♚"
}

# --- Оцінка позиції ---
piece_values = {
    chess.PAWN: 100,
    chess.KNIGHT: 320,
    chess.BISHOP: 330,
    chess.ROOK: 500,
    chess.QUEEN: 900,
    chess.KING: 20000
}

def evaluate_board(board):
    if board.is_checkmate():
        return -math.inf if board.turn else math.inf
    if board.is_stalemate() or board.is_insufficient_material():
        return 0

    value = 0
    for pt, val in piece_values.items():
        value += len(board.pieces(pt, chess.WHITE)) * val
        value -= len(board.pieces(pt, chess.BLACK)) * val

    # невеликий бонус за мобільність
    moves_count = len(list(board.legal_moves))
    value += 0.1 * moves_count if board.turn == chess.WHITE else -0.1 * moves_count
    return value

# --- Quiescence search ---
def quiescence(board, alpha, beta):
    stand_pat = evaluate_board(board)
    if stand_pat >= beta:
        return beta
    if alpha < stand_pat:
        alpha = stand_pat

    captures = [move for move in board.legal_moves if board.is_capture(move) or move.promotion]

    def capture_score(move):
        victim = board.piece_at(move.to_square)
        victim_val = piece_values.get(victim.piece_type, 0) if victim else 0
        attacker = board.piece_at(move.from_square)
        attacker_val = piece_values.get(attacker.piece_type, 0) if attacker else 0
        return (victim_val * 1000) - attacker_val

    captures.sort(key=capture_score, reverse=True)

    for move in captures:
        board.push(move)
        score = -quiescence(board, -beta, -alpha)
        board.pop()
        if score >= beta:
            return beta
        if score > alpha:
            alpha = score
    return alpha

# --- Transposition table ---
TTEntry = namedtuple("TTEntry", ["depth", "flag", "value", "best_move"])
transposition_table = {}

# --- Move ordering ---
def move_ordering(board, moves):
    scored = []
    for move in moves:
        score = 0
        if board.is_capture(move):
            victim = board.piece_at(move.to_square)
            score += (piece_values.get(victim.piece_type, 0) * 1000) if victim else 0
        if move.promotion:
            score += 9000
        zob = board.fen()
        tt = transposition_table.get(zob)
        if tt and tt.best_move == move:
            score += 20000
        scored.append((score, move))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [m for _, m in scored]

# --- Alpha-beta з TT та quiescence ---
def alphabeta(board, depth, alpha, beta, maximizing):
    zob = board.fen()
    tt = transposition_table.get(zob)
    if tt and tt.depth >= depth:
        if tt.flag == "EXACT":
            return tt.value, tt.best_move
        elif tt.flag == "LOWER":
            alpha = max(alpha, tt.value)
        elif tt.flag == "UPPER":
            beta = min(beta, tt.value)
        if alpha >= beta:
            return tt.value, tt.best_move

    if depth == 0:
        val = quiescence(board, alpha, beta)
        return val, None

    best_move = None
    if maximizing:
        max_eval = -math.inf
        moves = move_ordering(board, list(board.legal_moves))
        for move in moves:
            board.push(move)
            eval, _ = alphabeta(board, depth-1, alpha, beta, False)
            board.pop()
            if eval > max_eval:
                max_eval, best_move = eval, move
            alpha = max(alpha, eval)
            if alpha >= beta:
                break
        flag = "EXACT"
        if max_eval <= alpha:
            flag = "UPPER"
        elif max_eval >= beta:
            flag = "LOWER"
        transposition_table[zob] = TTEntry(depth, flag, max_eval, best_move)
        return max_eval, best_move
    else:
        min_eval = math.inf
        moves = move_ordering(board, list(board.legal_moves))
        for move in moves:
            board.push(move)
            eval, _ = alphabeta(board, depth-1, alpha, beta, True)
            board.pop()
            if eval < min_eval:
                min_eval, best_move = eval, move
            beta = min(beta, eval)
            if alpha >= beta:
                break
        flag = "EXACT"
        if min_eval <= alpha:
            flag = "UPPER"
        elif min_eval >= beta:
            flag = "LOWER"
        transposition_table[zob] = TTEntry(depth, flag, min_eval, best_move)
        return min_eval, best_move

# --- Ітеративне заглиблення ---
def find_best_move_iterative(board, max_depth):
    best = None
    for depth in range(1, max_depth+1):
        val, mv = alphabeta(board, depth, -math.inf, math.inf, board.turn == chess.WHITE)
        if mv:
            best = mv
    return best

# --- Отримання PV (лінії найкращих ходів) ---
def get_principal_variation(board, max_depth, max_length=4):
    pv = []
    clone = board.copy(stack=True)
    for _ in range(max_length):
        best = find_best_move_iterative(clone, max_depth)
        if not best:
            break
        pv.append(best)
        clone.push(best)
    return pv

def move_to_str(move):
    return move.uci() if move else "None"

# --- Малювання ---
def draw_board(screen, hint_move=None):
    colors = [WHITE, BLACK]
    for r in range(8):
        for c in range(8):
            color = colors[(r+c) % 2]
            pygame.draw.rect(screen, color, pygame.Rect(c*SQ_SIZE, r*SQ_SIZE, SQ_SIZE, SQ_SIZE))

    # підсвітка ходу
    if hint_move:
        surf = pygame.Surface((SQ_SIZE, SQ_SIZE), pygame.SRCALPHA)
        surf.fill(HINT_COLOR)
        from_sq = hint_move.from_square
        to_sq = hint_move.to_square
        from_c, from_r = chess.square_file(from_sq), 7 - chess.square_rank(from_sq)
        to_c, to_r = chess.square_file(to_sq), 7 - chess.square_rank(to_sq)
        screen.blit(surf, (from_c * SQ_SIZE, from_r * SQ_SIZE))
        screen.blit(surf, (to_c * SQ_SIZE, to_r * SQ_SIZE))

def draw_pieces(screen, board, font):
    for r in range(8):
        for c in range(8):
            square = chess.square(c, 7-r)
            piece = board.piece_at(square)
            if piece:
                symbol = UNICODE_PIECES[piece.symbol()]
                text_surface = font.render(symbol, True, (0, 0, 0))
                text_rect = text_surface.get_rect(center=(c*SQ_SIZE + SQ_SIZE//2, r*SQ_SIZE + SQ_SIZE//2))
                screen.blit(text_surface, text_rect)

# --- Основна гра ---
def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Шахи з AI (з підказками)")
    clock = pygame.time.Clock()

    font = pygame.font.SysFont("dejavusans", SQ_SIZE - 10)

    board = chess.Board()
    running = True
    selected_square = None
    player_color = chess.WHITE
    ai_max_depth = 3
    hint_move = None

    while running:
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                running = False
            elif e.type == pygame.MOUSEBUTTONDOWN and not board.is_game_over():
                if board.turn == player_color:
                    x, y = pygame.mouse.get_pos()
                    col, row = x // SQ_SIZE, y // SQ_SIZE
                    square = chess.square(col, 7-row)
                    if selected_square is None:
                        if board.piece_at(square) and board.piece_at(square).color == player_color:
                            selected_square = square
                    else:
                        move = chess.Move(selected_square, square)
                        if move in board.legal_moves:
                            board.push(move)
                        selected_square = None

        # Хід AI + підказки
        if not board.is_game_over() and board.turn != player_color:
            best_move = find_best_move_iterative(board, ai_max_depth)
            if best_move:
                print("AI рекомендує:", move_to_str(best_move))
                pv = get_principal_variation(board, ai_max_depth, max_length=4)
                print("AI PV:", " -> ".join(move_to_str(m) for m in pv))
                hint_move = best_move
                board.push(best_move)

        draw_board(screen, hint_move)
        draw_pieces(screen, board, font)
        pygame.display.flip()
        clock.tick(FPS)

    pygame.quit()

if __name__ == "__main__":
    main()
