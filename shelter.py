import sys
import os
import shutil
from PyQt6 import uic
from PyQt6.QtWidgets import QApplication, QMainWindow, QMessageBox, QTableWidgetItem, QFileDialog, QHeaderView, \
    QVBoxLayout, QFrame, QHBoxLayout, QLabel, QPushButton
from PyQt6.QtGui import QPixmap, QPainter, QColor, QBrush
from PyQt6.QtCore import Qt
from PyQt6.QtCharts import QChart, QChartView, QPieSeries
import test_data


class ShelterWindow(QMainWindow):
    def __init__(self, user):
        super().__init__()
        uic.loadUi('shelter3.ui', self)
        with open('style.qss', encoding='utf-8') as f:
            self.setStyleSheet(f.read())
        self.user = user

        self.setWindowTitle("Муртека: Кабинет приюта")

        # Загрузка логотипа в меню (если есть)
        pixmap_logo = QPixmap('logo.png')
        if not pixmap_logo.isNull() and hasattr(self, 'icon'):
            self.icon.setPixmap(pixmap_logo.scaled(50, 50, Qt.AspectRatioMode.KeepAspectRatio,
                                                   Qt.TransformationMode.SmoothTransformation))

        if hasattr(self, 'editProfileBtn'):
            self.editProfileBtn.clicked.connect(self.change_logo)
        self.load_all()

    def load_all(self):
        """Обновляет все данные на вкладке"""
        self.load_shelter_profile()
        self.load_stats()

    def load_stats(self):
        """Считает статистику и строит круговую диаграмму"""
        sid = self.user['id']
        total = free = rented = adopted = 0

        for pet in test_data.PETS:
            if pet['shelter_id'] == sid:
                total += 1
                if pet['status'] == 'свободен':
                    free += 1
                elif pet['status'] == 'на опеке':
                    rented += 1
                elif pet['status'] == 'усыновлён':
                    adopted += 1

        # --- Строим график ---
        series = QPieSeries()
        series.append("Свободны", free)
        series.append("На опеке", rented)
        series.append("Усыновлены", adopted)

        slices = series.slices()
        if len(slices) >= 3:
            slices[0].setBrush(QColor("#2A9D8F"))  # Зеленый
            slices[1].setBrush(QColor("#E7BE96"))  # Бежевый
            slices[2].setBrush(QColor("#F0745D"))  # Красный

        chart = QChart()
        chart.addSeries(series)
        chart.setTitle(f"Всего питомцев: {total}")
        chart.legend().setAlignment(Qt.AlignmentFlag.AlignBottom)
        chart.setBackgroundBrush(QBrush(QColor("#FFFFFF")))
        chart.setBackgroundRoundness(10)

        chart_view = QChartView(chart)
        chart_view.setRenderHint(QPainter.RenderHint.Antialiasing)

        if hasattr(self, 'chartContainer'):
            if self.chartContainer.layout() is None:
                layout = QVBoxLayout(self.chartContainer)
                layout.setContentsMargins(0, 0, 0, 0)
                self.chartContainer.setLayout(layout)
            # Очищаем старый график перед добавлением нового
            for i in reversed(range(self.chartContainer.layout().count())):
                self.chartContainer.layout().itemAt(i).widget().setParent(None)
            self.chartContainer.layout().addWidget(chart_view)

    def load_shelter_profile(self):
        """Загружает имя, телефон и логотип приюта в визитку"""
        # ИСПОЛЬЗУЕМ QLineEdit (nameEdit и phoneEdit)
        if hasattr(self, 'nameEdit'):
            self.nameEdit.setText(self.user['name'])
        if hasattr(self, 'phoneEdit'):
            self.phoneEdit.setText(self.user['phone'])
        current_dir = os.path.dirname(os.path.abspath(__file__))
        logo_file = os.path.join(current_dir, 'logo.png')

        if os.path.exists(logo_file) and hasattr(self, 'pic'):
            pixmap = QPixmap(logo_file)
            self.pic.setPixmap(
                pixmap.scaled(100, 100, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        elif hasattr(self, 'pic'):
            self.pic.setText("Логотип не найден")



    def change_logo(self):
        """Открывает окно выбора файла для загрузки нового логотипа"""
        file_name, _ = QFileDialog.getOpenFileName(self, "Выберите логотип", "", "Images (*.png *.jpg *.jpeg)")
        if file_name:
            new_logo_name = f"shelter_{self.user['id']}.png"
            shutil.copy(file_name, new_logo_name)
            self.load_shelter_profile()
            if hasattr(self, 'errorLabel'):
                self.errorLabel.setText("Логотип обновлен!")


if __name__ == '__main__':
    app = QApplication(sys.argv)
    ex = ShelterWindow(test_data.USERS[0])
    ex.show()
    sys.exit(app.exec())