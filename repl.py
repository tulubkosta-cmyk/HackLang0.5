# -*- coding: utf-8 -*-
"""
REPL для HackLang v0.5 с поддержкой компиляции и виртуальной машины
"""

import sys
import os
import time
from .lexer import Lexer
from .parser import Parser
from .interpreter import HackLangRuntime, ReturnException
from .builtins import register_all
from .hal import HAL
from .compiler import HackCompiler
from .vm import VM

# Цвета
try:
    import colorama
    colorama.init()
    GREEN = colorama.Fore.GREEN
    YELLOW = colorama.Fore.YELLOW
    RED = colorama.Fore.RED
    CYAN = colorama.Fore.CYAN
    MAGENTA = colorama.Fore.MAGENTA
    RESET = colorama.Style.RESET_ALL
except:
    GREEN = YELLOW = RED = CYAN = MAGENTA = RESET = ''

class HackREPL:
    def __init__(self, lib_path=None):
        self.runtime = HackLangRuntime(lib_path)
        register_all(self.runtime)
        self.hal = HAL(dev_mode=False)
        self.compiler = HackCompiler()
        self.vm = VM()
        self.mode = 'interp'  # 'interp' или 'vm'
        self.last_bytecode = None
        self.last_code = ''
        self.buffer = []
        self.paste_mode = False

    def run(self):
        print(f"{CYAN}HackLang v0.5 (режим: интерпретация){RESET}")
        print("Команды: :help, :exit, :paste, :mode, :compile, :run, :dis, :hal")

        while True:
            try:
                if self.paste_mode:
                    line = input(f"{YELLOW}(paste) {RESET}")
                else:
                    line = input(f"{GREEN}>> {RESET}")
            except (EOFError, KeyboardInterrupt):
                if self.paste_mode:
                    self._end_paste()
                else:
                    print(f"{MAGENTA}\nПока, Костя!{RESET}")
                    break

            line = line.rstrip('\n')
            if not self.paste_mode:
                # Обработка команд
                if line == ':exit':
                    break
                elif line == ':help':
                    self._show_help()
                    continue
                elif line == ':paste':
                    self.paste_mode = True
                    self.buffer = []
                    print(f"{YELLOW}Режим вставки. Введите код, завершите пустой строкой или Ctrl+D.{RESET}")
                    continue
                elif line == ':mode':
                    self._toggle_mode()
                    continue
                elif line == ':compile':
                    self._compile_buffer()
                    continue
                elif line == ':run':
                    self._run_bytecode()
                    continue
                elif line == ':dis':
                    self._disassemble()
                    continue
                elif line == ':hal':
                    self._hal_status()
                    continue
                elif line.startswith(':dev'):
                    self._toggle_dev_mode()
                    continue
                elif line.strip() == '':
                    continue

            if self.paste_mode:
                if line == '' or line == ':end':
                    self._end_paste()
                else:
                    self.buffer.append(line)
            else:
                # Обычный ввод строки
                self._execute_line(line)

    def _show_help(self):
        print(f"{CYAN}Команды REPL:{RESET}")
        print("  :exit          – выход")
        print("  :help          – эта справка")
        print("  :paste         – режим многострочного ввода")
        print("  :mode          – переключить режим (интерпретация/VM)")
        print("  :compile       – скомпилировать код в байт-код")
        print("  :run           – выполнить последний скомпилированный байт-код")
        print("  :dis           – показать байт-код")
        print("  :hal           – статистика H.A.L.")
        print("  :dev on/off    – включить/выключить режим разработчика")

    def _toggle_mode(self):
        if self.mode == 'interp':
            self.mode = 'vm'
            print(f"{CYAN}Режим: выполнение через VM{RESET}")
        else:
            self.mode = 'interp'
            print(f"{CYAN}Режим: интерпретация{RESET}")

    def _toggle_dev_mode(self, arg=None):
        if arg == 'on':
            self.hal.set_dev_mode(True)
        elif arg == 'off':
            self.hal.set_dev_mode(False)
        else:
            print(f"{RED}Использование: :dev on|off{RESET}")

    def _compile_buffer(self):
        if not self.buffer:
            if not self.last_code:
                print(f"{RED}Нет кода для компиляции{RESET}")
                return
            code = self.last_code
        else:
            code = '\n'.join(self.buffer)
        try:
            self.last_bytecode = self.compiler.compile_to_bytecode(code)
            print(f"{GREEN}Байт-код сгенерирован.{RESET}")
            # Показываем статистику H.A.L.
            fixed_code, issues = self.hal.analyze_and_fix(code)
            if issues:
                self.hal.print_report()
        except Exception as e:
            print(f"{RED}Ошибка компиляции: {e}{RESET}")

    def _run_bytecode(self):
        if self.last_bytecode is None:
            print(f"{RED}Сначала выполните :compile{RESET}")
            return
        self.vm.load(self.last_bytecode)
        start = time.time()
        try:
            self.vm.run()
        except Exception as e:
            print(f"{RED}Ошибка выполнения: {e}{RESET}")
        elapsed = time.time() - start
        # Статистика H.A.L. для разработчика
        _, issues = self.hal.analyze_and_fix(self.last_code, elapsed)
        if self.hal.dev_mode:
            print(f"{CYAN}Время выполнения: {elapsed:.4f} с{RESET}")

    def _disassemble(self):
        if self.last_bytecode is None:
            print(f"{RED}Нет байт-кода{RESET}")
            return
        print(f"{CYAN}Байт-код:{RESET}")
        for i, instr in enumerate(self.last_bytecode):
            print(f"  {i:3d}: {instr}")

    def _hal_status(self):
        stats = self.hal.report()
        print(f"{CYAN}Статистика H.A.L.:{RESET}")
        for k, v in stats.items():
            print(f"  {k}: {v}")

    def _end_paste(self):
        self.paste_mode = False
        code = '\n'.join(self.buffer)
        self.buffer = []
        if code.strip():
            self.last_code = code
            if self.mode == 'interp':
                self._execute_code(code)
            else:
                # В режиме VM автоматически компилируем и выполняем
                try:
                    self.last_bytecode = self.compiler.compile_to_bytecode(code)
                    self._run_bytecode()
                except Exception as e:
                    print(f"{RED}Ошибка: {e}{RESET}")
        else:
            print(f"{YELLOW}Пустой код, ничего не выполнено.{RESET}")

    def _execute_line(self, line):
        if line.strip():
            self.last_code = line
            if self.mode == 'interp':
                self._execute_code(line)
            else:
                try:
                    self.last_bytecode = self.compiler.compile_to_bytecode(line)
                    self._run_bytecode()
                except Exception as e:
                    print(f"{RED}Ошибка: {e}{RESET}")

    def _execute_code(self, code):
        try:
            lexer = Lexer(code)
            tokens = lexer.tokenize()
            parser = Parser(tokens)
            prog = parser.parse_program()
            start = time.time()
            self.runtime.run(prog)
            elapsed = time.time() - start
            fixed_code, issues = self.hal.analyze_and_fix(code, elapsed)
            if issues:
                self.hal.print_report()
            if self.hal.dev_mode and elapsed > 0.1:
                print(f"{CYAN}Время выполнения: {elapsed:.4f} с{RESET}")
        except Exception as e:
            print(f"{RED}Ошибка: {e}{RESET}")

def repl(lib_path=None):
    repl_obj = HackREPL(lib_path)
    repl_obj.run()

def run_file(filename, lib_path=None):
    repl_obj = HackREPL(lib_path)
    with open(filename, 'r', encoding='utf-8') as f:
        code = f.read()
    repl_obj.last_code = code
    repl_obj._execute_code(code)