import math
import pathlib
from typing import Callable

import cadquery as cq
from cadquery import exporters, Vector


class Rod:
    def __init__(self, p1: Vector, p2: Vector, name: str, section_func: Callable = None):
        if not section_func:
            section_func = Rod.square(30, 20, 10)
        self.p1 = p1
        self.p2 = p2
        self.name = name
        self.section_func = section_func

    def calc(self):
        return self.section_func(self.p1, self.p2)

    @staticmethod
    def _rotate_around_start(rod, direction):
        # Вектор, вдоль которого создан стержень (ось Z)
        z_axis = cq.Vector(0, 0, 1)

        # Находим единичный вектор направления
        v = direction.normalized()

        # Находим ось вращения (перпендикуляр к плоскости, образованной v и z_axis)
        rotation_axis = z_axis.cross(v)

        # Находим угол между векторами
        cos_angle = z_axis.dot(v)
        angle = math.degrees(math.acos(cos_angle))

        if rotation_axis.Length:
            # Поворачиваем цилиндр
            rod = rod.rotate(
                (0, 0, 0),  # Начальная точка оси вращения
                (rotation_axis.x, rotation_axis.y, rotation_axis.z),  # Ось вращения
                angle
            )

        return rod

    @staticmethod
    def pipe(diameter, thickness):
        def inner(p1: Vector, p2: Vector):
            # Вектор направления
            direction = p2 - p1
            length = direction.Length

            # Создаем цилиндр вдоль оси Z
            rod = (
                cq.Workplane("XY")
                .circle(diameter / 2)
                .circle((diameter - 2 * thickness) / 2)
                .extrude(length)  # Цилиндр растет вдоль Z
            )

            rod = Rod._rotate_around_start(rod, direction)

            # Перемещаем в точку p1
            rod = rod.translate((p1.x, p1.y, p1.z))

            return rod

        return inner

    @staticmethod
    def square(width, height, thickness):
        def inner(p1: Vector, p2: Vector):
            # Вектор направления
            direction = p2 - p1
            length = direction.Length

            # Создаем призму вдоль оси Z
            rod = (
                cq.Workplane("XY")
                .rect(width, height)
                .rect(width - thickness, height - thickness)
                .extrude(length)  # Цилиндр растет вдоль Z
            )

            proj_d = Vector(direction.x, direction.y)
            if proj_d.Length:
                pre_rotate_angle = proj_d.getAngle(Vector(1, 0))
            else:
                pre_rotate_angle = 0

            # доворачиваем стержень так, чтобы его сечение было расположенно относительно пл-то вращения
            # также, как и до этого - относительно плоскостей системы координат
            rod = rod.rotate((0, 0, 0), (0, 0, 1), math.degrees(pre_rotate_angle))
            rod = Rod._rotate_around_start(rod, direction)

            # Перемещаем в точку p1
            rod = rod.translate((p1.x, p1.y, p1.z))

            return rod

        return inner


class TrussPrism:
    def __init__(self, length, vertex_num):

        pass


def add_truss(truss, base_vect: Vector = None, length=1000, height=200, width=200,
              segments=5, stand_type=None, diagonal_type=None, name=""):
    """
    Создание пространственной ферменной конструкции

    Параметры:
    base_vect - вектор до центра заднего сечения фермы
    length - длина фермы
    height - высота фермы
    width - ширина фермы
    pipe_diameter - диаметр труб
    pipe_thickness - толщина стенки труб
    segments - количество сегментов по длине
    """

    if not diagonal_type:
        diagonal_type = Rod.pipe(20, 3)

    if not stand_type:
        stand_type = Rod.square(30, 20, 10)

    if not base_vect:
        base_vect = Vector(0, 0, 0)

    # Создаем узлы фермы
    nodes = []

    # Нижний пояс
    for i in range(segments + 1):
        x = i * length / segments
        nodes.append({
            'pos': base_vect + cq.Vector(x, -width / 2, -height / 2),
            'type': 'bottom_front'
        })
        nodes.append({
            'pos': base_vect + cq.Vector(x, width / 2, -height / 2),
            'type': 'bottom_back'
        })

    # Верхний пояс
    for i in range(segments + 1):
        x = i * length / segments
        nodes.append({
            'pos': base_vect + cq.Vector(x, -width / 2, height / 2),
            'type': 'top_front'
        })
        nodes.append({
            'pos': base_vect + cq.Vector(x, width / 2, height / 2),
            'type': 'top_back'
        })

    # Создаем элементы фермы
    elements = []

    # Продольные элементы (пояса)
    # Нижний пояс
    for i in range(segments):
        # Передний нижний
        p1 = nodes[i * 2]['pos']
        p2 = nodes[(i + 1) * 2]['pos']
        elements.append(Rod(p1, p2, 'bottom_chord_front', stand_type))

        # Задний нижний
        p1 = nodes[i * 2 + 1]['pos']
        p2 = nodes[(i + 1) * 2 + 1]['pos']
        elements.append(Rod(p1, p2, 'bottom_chord_back', stand_type))

    # Верхний пояс
    bottom_nodes_count = (segments + 1) * 2
    for i in range(segments):
        # Передний верхний
        p1 = nodes[bottom_nodes_count + i * 2]['pos']
        p2 = nodes[bottom_nodes_count + (i + 1) * 2]['pos']
        elements.append(Rod(p1, p2, 'top_chord_front', stand_type))

        # Задний верхний
        p1 = nodes[bottom_nodes_count + i * 2 + 1]['pos']
        p2 = nodes[bottom_nodes_count + (i + 1) * 2 + 1]['pos']
        elements.append(Rod(p1, p2, 'top_chord_back', stand_type))

    # Вертикальные стойки
    for i in range(segments + 1):
        # Передние
        p1 = nodes[i * 2]['pos']
        p2 = nodes[bottom_nodes_count + i * 2]['pos']
        elements.append(Rod(p1, p2, 'vertical_front', stand_type))

        # Задние
        p1 = nodes[i * 2 + 1]['pos']
        p2 = nodes[bottom_nodes_count + i * 2 + 1]['pos']
        elements.append(Rod(p1, p2, 'vertical_back', stand_type))

    # Горизонтальные связи (между передними и задними узлами)
    for i in range(segments + 1):
        # Нижние
        p1 = nodes[i * 2]['pos']
        p2 = nodes[i * 2 + 1]['pos']
        elements.append(Rod(p1, p2, 'horizontal_bottom', stand_type))

        # Верхние
        p1 = nodes[bottom_nodes_count + i * 2]['pos']
        p2 = nodes[bottom_nodes_count + i * 2 + 1]['pos']
        elements.append(Rod(p1, p2, 'horizontal_top', stand_type))

    # Диагональные раскосы (для жесткости)
    for i in range(segments):
        # Передняя грань
        p1 = nodes[i * 2]['pos']  # нижний передний левый
        p2 = nodes[bottom_nodes_count + (i + 1) * 2]['pos']  # верхний передний правый
        elements.append(Rod(p1, p2, 'diag_front_1', diagonal_type))

        p1 = nodes[(i + 1) * 2]['pos']  # нижний передний правый
        p2 = nodes[bottom_nodes_count + i * 2]['pos']  # верхний передний левый
        elements.append(Rod(p1, p2, 'diag_front_2', diagonal_type))

        # Задняя грань
        p1 = nodes[i * 2 + 1]['pos']
        p2 = nodes[bottom_nodes_count + (i + 1) * 2 + 1]['pos']
        elements.append(Rod(p1, p2, 'diag_back_1', diagonal_type))

        p1 = nodes[(i + 1) * 2 + 1]['pos']
        p2 = nodes[bottom_nodes_count + i * 2 + 1]['pos']
        elements.append(Rod(p1, p2, 'diag_back_2', diagonal_type))

        # Боковые раскосы (горизонтальные диагонали)
        p1 = nodes[i * 2]['pos']  # нижний передний
        p2 = nodes[bottom_nodes_count + i * 2 + 1]['pos']  # верхний задний
        elements.append(Rod(p1, p2, 'diag_side_1', diagonal_type))

        p1 = nodes[i * 2 + 1]['pos']  # нижний задний
        p2 = nodes[bottom_nodes_count + i * 2]['pos']  # верхний передний
        elements.append(Rod(p1, p2, 'diag_side_2', diagonal_type))

    # Создаем все элементы
    for i, rod in enumerate(elements):
        rod_detail = rod.calc()
        if rod_detail:
            truss.add(rod_detail, name=f"{name}_{rod.name}_{i}")

    return truss


# Создаем пустую сборку
truss = cq.Assembly()

# Создаем ферму с нужными параметрами
add_truss(
    truss,
    Vector(0, -950, 1850),
    length=26210,  # длина 2 метра
    height=1300,  # высота 40 см
    width=300,  # ширина 30 см
    segments=12,  # 8 сегментов по длине
    stand_type=Rod.square(50, 60, 20),  # диаметр трубы 20 мм, толщина стенки 2 мм
    diagonal_type=Rod.pipe(50, 20),
    name="left"
)

add_truss(
    truss,
    Vector(0, 950, 1850),
    length=26210,  # длина 2 метра
    height=1300,  # высота 40 см
    width=300,  # ширина 30 см
    segments=12,  # 8 сегментов по длине
    stand_type=Rod.square(50, 60, 20),  # диаметр трубы 20 мм, толщина стенки 2 мм
    diagonal_type=Rod.pipe(50, 20),
    name="right"
)

# Создаём незанятую папку
i = 0
for direct in pathlib.Path(__file__).parent.glob("V*"):
    j = int(direct.name[1:])
    if j > i:
        i = j

output_dir = pathlib.Path(__file__).parent / f"V{i + 1}"

output_dir.mkdir()

output_file = output_dir / "truss_construction.step"

# Сохраняем в STEP
exporters.export(truss.toCompound(), str(output_file))
print(f"Ферма сохранена в {output_file}")

# Для визуализации (опционально)
"""try:
    from cadquery import exporters

    # Создаем упрощенную версию для быстрого просмотра
    preview_truss = create_truss(
        length=500, height=100, width=75,
        pipe_diameter=10, pipe_thickness=2,
        segments=4
    )
    show_object(preview_truss.toCompound())
except:
    pass"""
