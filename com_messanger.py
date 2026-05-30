import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import serial
import serial.tools.list_ports
import threading
import time
from datetime import datetime

#чтобы использовать pip, перед ним пишем "py -m"
#py -m auto_py_to_exe  -> в консоль, чтобы вывести в exe

class SerialTerminal:
    def __init__(self, root):
        self.root = root
        self.root.title("COM Port Terminal")
        self.root.geometry("900x600")
        self.root.minsize(600, 400)
        
        self.serial_connection = None
        self.is_connected = False
        self.read_thread = None
        
        self.setup_ui()
        self.refresh_ports()
        
        # Привязка Enter к отправке сообщения
        self.message_entry.bind('<Return>', self.send_message_event)
        
        # Обработка закрытия окна
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
    
    def setup_ui(self):
        # === Верхняя панель с настройками ===
        top_frame = ttk.Frame(self.root, padding="5")
        top_frame.pack(fill=tk.X, side=tk.TOP)
        
        # Выбор COM порта (сделал шире)
        ttk.Label(top_frame, text="COM порт:").pack(side=tk.LEFT, padx=(0, 5))
        self.com_port_var = tk.StringVar()
        self.com_port_combo = ttk.Combobox(top_frame, textvariable=self.com_port_var, width=40, state="readonly")  # Было 12, стало 30
        self.com_port_combo.pack(side=tk.LEFT, padx=(0, 10))
        
        # Скорость (бод)
        ttk.Label(top_frame, text="Скорость:").pack(side=tk.LEFT, padx=(0, 5))
        self.baudrate_var = tk.StringVar(value="115200")
        self.baudrate_combo = ttk.Combobox(top_frame, textvariable=self.baudrate_var, 
                                           values=["9600", "19200", "38400", "57600", "115200", "230400", "460800"],
                                           width=10, state="readonly")
        self.baudrate_combo.pack(side=tk.LEFT, padx=(0, 10))
        
        # Кнопка подключения/отключения
        self.connect_btn = ttk.Button(top_frame, text="Подключиться", command=self.toggle_connection)
        self.connect_btn.pack(side=tk.LEFT, padx=(0, 5))
        
        # Кнопка обновления списка портов
        self.refresh_btn = ttk.Button(top_frame, text="Обновить", command=self.refresh_ports)
        self.refresh_btn.pack(side=tk.LEFT, padx=(0, 10))
        
        # Кнопка очистки лога
        self.clear_btn = ttk.Button(top_frame, text="Очистить лог", command=self.clear_log)
        self.clear_btn.pack(side=tk.LEFT)
        
        # Статус подключения
        self.status_label = ttk.Label(top_frame, text="● Отключено", foreground="red")
        self.status_label.pack(side=tk.RIGHT, padx=(10, 0))
        
        # === Диалоговое окно с прокруткой ===
        self.log_area = scrolledtext.ScrolledText(self.root, wrap=tk.WORD, font=("Consolas", 10))
        self.log_area.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Настройка цветов для лога
        self.log_area.tag_config("sent", foreground="blue")
        self.log_area.tag_config("received", foreground="green")
        self.log_area.tag_config("system", foreground="orange")
        self.log_area.tag_config("error", foreground="red")
        
        # === Нижняя панель с полем ввода ===
        bottom_frame = ttk.Frame(self.root, padding="5")
        bottom_frame.pack(fill=tk.X, side=tk.BOTTOM)
        
        ttk.Label(bottom_frame, text="Сообщение:").pack(side=tk.LEFT, padx=(0, 5))
        
        self.message_entry = ttk.Entry(bottom_frame, font=("Consolas", 11))
        self.message_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        
        self.send_btn = ttk.Button(bottom_frame, text="Отправить (Enter)", command=self.send_message, state=tk.DISABLED)
        self.send_btn.pack(side=tk.RIGHT)
        
        # Статус ввода (символы)
        self.char_count_label = ttk.Label(bottom_frame, text="0/30")
        self.char_count_label.pack(side=tk.RIGHT, padx=(0, 5))
        
        # Отслеживание длины ввода
        self.message_entry.bind('<KeyRelease>', self.update_char_count)
    
    def refresh_ports(self):
        """Обновление списка доступных COM портов"""
        ports = serial.tools.list_ports.comports()
        port_names = [f"{port.device} - {port.description}" for port in ports]
        
        if not port_names:
            port_names = ["Порты не найдены"]
            self.com_port_combo.configure(values=port_names, state="disabled")
            self.com_port_var.set("Порты не найдены")
        else:
            self.com_port_combo.configure(values=port_names, state="readonly")
            self.com_port_var.set(port_names[0])
    
    def clear_log(self):
        """Очистка диалогового окна с логами"""
        self.log_area.delete(1.0, tk.END)
        self.add_log("Лог очищен", "system")
    
    def toggle_connection(self):
        """Подключение или отключение от COM порта"""
        if self.is_connected:
            self.disconnect()
        else:
            self.connect()
    
    def connect(self):
        """Подключение к COM порту"""
        port_info = self.com_port_var.get()
        if not port_info or port_info == "Порты не найдены":
            messagebox.showerror("Ошибка", "Выберите COM порт")
            return
        
        # Извлекаем имя порта (до пробела)
        port = port_info.split(" - ")[0]
        baudrate = int(self.baudrate_var.get())
        
        try:
            self.serial_connection = serial.Serial(
                port=port,
                baudrate=baudrate,
                timeout=0.1,  # Небольшой таймаут для чтения
                write_timeout=1
            )
            
            self.is_connected = True
            self.connect_btn.config(text="Отключиться")
            self.status_label.config(text="● Подключено", foreground="green")
            self.send_btn.config(state=tk.NORMAL)
            self.message_entry.config(state=tk.NORMAL)
            
            self.add_log(f"Подключено к {port} на скорости {baudrate} бод", "system")
            
            # Запуск потока для чтения данных
            self.read_thread = threading.Thread(target=self.read_from_port, daemon=True)
            self.read_thread.start()
            
            # Отключаем выбор настроек при подключении
            self.com_port_combo.config(state="disabled")
            self.baudrate_combo.config(state="disabled")
            self.refresh_btn.config(state="disabled")
            self.clear_btn.config(state="disabled")  # Тоже отключаем кнопку очистки
            
        except serial.SerialException as e:
            messagebox.showerror("Ошибка подключения", str(e))
            self.add_log(f"Ошибка подключения: {str(e)}", "error")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))
            self.add_log(f"Неизвестная ошибка: {str(e)}", "error")
    
    def disconnect(self):
        """Отключение от COM порта"""
        self.is_connected = False
        
        if self.serial_connection and self.serial_connection.is_open:
            self.serial_connection.close()
        
        self.connect_btn.config(text="Подключиться")
        self.status_label.config(text="● Отключено", foreground="red")
        self.send_btn.config(state=tk.DISABLED)
        self.message_entry.config(state=tk.DISABLED)
        
        self.add_log("Отключено от COM порта", "system")
        
        # Включаем настройки обратно
        self.com_port_combo.config(state="readonly")
        self.baudrate_combo.config(state="readonly")
        self.refresh_btn.config(state=tk.NORMAL)
        self.clear_btn.config(state=tk.NORMAL)  # Включаем кнопку очистки
    
    def read_from_port(self):
        """Поток для чтения данных из COM порта"""
        while self.is_connected and self.serial_connection and self.serial_connection.is_open:
            try:
                if self.serial_connection.in_waiting > 0:
                    data = self.serial_connection.readline()
                    if data:
                        try:
                            # Пытаемся декодировать как UTF-8
                            message = data.decode('utf-8', errors='ignore').rstrip('\r\n')
                            # Убрано условие if message - теперь показываем даже пустые строки
                            if message == "":
                                self.root.after(0, self.add_log, " ", "received")
                            else:
                                self.root.after(0, self.add_log, message, "received")
                        except:
                            # Если не удалось декодировать, выводим сырые байты
                            self.root.after(0, self.add_log, f"[HEX] {data.hex()}", "received")
                
                time.sleep(0.01)  # Небольшая задержка для снижения нагрузки на CPU
                
            except serial.SerialException:
                self.root.after(0, self.disconnect)
                self.root.after(0, self.add_log, "Потеряно соединение с портом", "error")
                break
            except Exception as e:
                self.root.after(0, self.add_log, f"Ошибка чтения: {str(e)}", "error")
                break
    
    def send_message(self):
        """Отправка сообщения через COM порт"""
        if not self.is_connected or not self.serial_connection:
            self.add_log("Нет подключения к COM порту", "error")
            return
        
        message = self.message_entry.get()
        if not message.strip():
            return
        
        try:
            # Отправляем сообщение с символом новой строки
            self.serial_connection.write((message + '\n').encode('utf-8'))
            self.serial_connection.flush()
            
            # Логируем отправленное сообщение
            self.add_log(message, "sent")
            
            # Очищаем поле ввода
            self.message_entry.delete(0, tk.END)
            self.update_char_count()
            
        except serial.SerialTimeoutException:
            self.add_log("Таймаут при отправке данных", "error")
        except serial.SerialException as e:
            self.add_log(f"Ошибка отправки: {str(e)}", "error")
            self.disconnect()
        except Exception as e:
            self.add_log(f"Неизвестная ошибка при отправке: {str(e)}", "error")
    
    def send_message_event(self, event):
        """Обработчик нажатия Enter"""
        self.send_message()
    
    def add_log(self, message, message_type="system"):
        """Добавление сообщения в лог с временной меткой"""
        timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]  # Точность до миллисекунд
        
        # Определяем префикс в зависимости от типа сообщения
        if message_type == "sent":
            prefix = "→"
            tag = "sent"
        elif message_type == "received":
            prefix = "←"
            tag = "received"
        elif message_type == "error":
            prefix = "⚠"
            tag = "error"
        else:
            prefix = "●"
            tag = "system"
        
        formatted_message = f"[{timestamp}] {prefix} {message}"
        
        # Вставляем сообщение в конец и прокручиваем
        self.log_area.insert(tk.END, formatted_message + "\n", tag)
        self.log_area.see(tk.END)
        
        # Ограничиваем размер лога (оставляем последние 10000 строк)
        line_count = int(self.log_area.index('end-1c').split('.')[0])
        if line_count > 10000:
            self.log_area.delete('1.0', f'{line_count - 9000}.0')
    
    def update_char_count(self, event=None):
        """Обновление счетчика символов"""
        current_len = len(self.message_entry.get())
        self.char_count_label.config(text=f"{current_len}/30")
        
        # Визуальное предупреждение при превышении 30 символов
        if current_len > 30:
            self.char_count_label.config(foreground="red")
        else:
            self.char_count_label.config(foreground="black")
    
    def on_closing(self):
        """Корректное закрытие приложения"""
        if self.is_connected:
            self.disconnect()
        self.root.destroy()


def main():
    root = tk.Tk()
    app = SerialTerminal(root)
    root.mainloop()


if __name__ == "__main__":
    main()