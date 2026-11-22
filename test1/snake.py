import curses
import random
import time


def main(stdscr):
    # Настройки экрана
    height, width = stdscr.getmaxyx()
    
    # Сбываем стандартный курсор и устанавливаем цвета
    curses.curs_set(0)  # Скрыть курсор
    stdscr.nodelay(1)   # Отключить ожидание клавиш
    
    # Инициализация цветов
    curses.start_color()
    curses.init_pair(1, curses.COLOR_GREEN, curses.COLOR_BLACK)  # Змейка
    curses.init_pair(2, curses.COLOR_RED, curses.COLOR_BLACK)    # Еда
    curses.init_pair(3, curses.COLOR_WHITE, curses.COLOR_BLACK)  # Текст
    
    # Начальные параметры змеи
    snake = [(5, 10), (5, 9), (5, 8)]  # Голова в (5, 10)
    food_x, food_y = 5, 12
    score = 0
    direction = curses.KEY_RIGHT  # Начальное направление
    
    snake_length = len(snake)
    
    while True:
        stdscr.clear()
        
        # Отрисовка заголовка со счетом
        stdscr.attron(curses.color_pair(3))
        stdscr.addstr(0, width // 4 - len("Snake Game") // 2, " Snake Game - Score: {}".format(score), curses.A_BOLD)
        stdscr.attroff(curses.color_pair(3))
        
        # Отрисовка змеи
        for segment in snake:
            stdscr.attron(curses.color_pair(1))
            try:
                stdscr.addch(segment[0], segment[1], curses.A_BLOCK_CHARS, curses.color_pair(1))
            except:
                pass
            stdscr.attroff(curses.color_pair(1))
        
        # Отрисовка еды
        stdscr.attron(curses.color_pair(2))
        try:
            stdscr.addch(food_y, food_x, 'O', curses.A_BLOCK_CHARS, curses.color_pair(2))
        except:
            pass
        stdscr.attroff(curses.color_pair(2))
        
        # Отрисовка границ
        for i in range(height):
            try:
                stdscr.addch(i, 0, '█')
                stdscr.addch(i, width - 1, '█')
            except:
                pass
        try:
            for j in range(width):
                stdscr.addch(0, j, '▒')
                stdscr.addch(height - 1, j, '▒')
        except:
            pass
        
        stdscr.refresh()
        
        # Обработка нажатых клавиш
        key = stdscr.getch()
        
        if key == curses.KEY_EXIT or key == ord('q'):
            break
        
        elif key in [curses.KEY_UP, ord('w')]:
            if direction != curses.KEY_DOWN:
                direction = curses.KEY_UP
        elif key in [curses.KEY_DOWN, ord('s')]:
            if direction != curses.KEY_UP:
                direction = curses.KEY_DOWN
        elif key in [curses.KEY_LEFT, ord('a')]:
            if direction != curses.KEY_RIGHT:
                direction = curses.KEY_LEFT
        elif key in [curses.KEY_RIGHT, ord('d')]:
            if direction != curses.KEY_LEFT:
                direction = curses.KEY_RIGHT
        
        # Вычисляем новое положение головы
        head_x, head_y = snake[0]
        
        if direction == curses.KEY_UP:
            head_y -= 1
        elif direction == curses.KEY_DOWN:
            head_y += 1
        elif direction == curses.KEY_LEFT:
            head_x -= 1
        elif direction == curses.KEY_RIGHT:
            head_x += 1
        
        # Создаем новую голову
        new_head = (head_y, head_x)
        
        # Проверка на столкновение со стенами
        if new_head[0] < 0 or new_head[0] >= height or new_head[1] < 0 or new_head[1] >= width:
            break
        
        # Проверка на столкновение с хвостом
        if new_head in snake:
            break
        
        # Добавляем новую голову
        snake.insert(0, new_head)
        
        # Удаляем хвост, если не съели еду
        if (new_head[0], new_head[1]) != (food_y, food_x):
            snake.pop()
        else:
            # Съели еду — генерируем новую
            while True:
                food_x = random.randint(0, width - 1)
                food_y = random.randint(0, height - 1)
                if (food_x, food_y) not in snake:
                    break
            
            score += 10
        
        # Небольшая задержка для плавности
        time.sleep(0.2)
    
    stdscr.getch()


if __name__ == "__main__":
    curses.wrapper(main)
