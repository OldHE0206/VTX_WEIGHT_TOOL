# -*- coding: utf-8 -*-
import maya.cmds as cmds
from PySide2 import QtWidgets, QtCore

class VertexWeightEditor(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super(VertexWeightEditor, self).__init__(parent)
        self.setWindowTitle("顶点权重编辑器")
        self.setMinimumSize(700, 450)

        # 添加最小化、最大化按钮
        self.setWindowFlags(
            self.windowFlags() |
            QtCore.Qt.WindowMinimizeButtonHint |
            QtCore.Qt.WindowMaximizeButtonHint
        )

        # 内部数据
        self.skin_cluster = None
        self.components = []
        self.influences = []
        self.spinbox_matrix = []

        self.init_ui()
        self.refresh_from_selection()

    def init_ui(self):
        main_layout = QtWidgets.QVBoxLayout(self)

        # 信息标签
        self.info_label = QtWidgets.QLabel("未选择顶点")
        main_layout.addWidget(self.info_label)

        # 表格控件
        self.table = QtWidgets.QTableWidget()
        self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectItems)
        main_layout.addWidget(self.table)

        # 批量赋值区域
        batch_layout = QtWidgets.QHBoxLayout()
        batch_layout.addWidget(QtWidgets.QLabel("批量赋值:"))
        self.batch_spinbox = QtWidgets.QDoubleSpinBox()
        self.batch_spinbox.setRange(0.0, 1.0)
        self.batch_spinbox.setDecimals(3)
        self.batch_spinbox.setSingleStep(0.001)
        self.batch_spinbox.setButtonSymbols(QtWidgets.QAbstractSpinBox.NoButtons)
        self.batch_spinbox.setValue(0.5)
        batch_layout.addWidget(self.batch_spinbox)

        apply_sel_btn = QtWidgets.QPushButton("应用到所选")
        apply_sel_btn.clicked.connect(self.apply_to_selected_cells)
        batch_layout.addWidget(apply_sel_btn)
        batch_layout.addStretch()
        main_layout.addLayout(batch_layout)

        # 底部状态和按钮
        bottom_layout = QtWidgets.QHBoxLayout()

        self.global_sum_label = QtWidgets.QLabel("")
        bottom_layout.addWidget(self.global_sum_label, 1)

        self.pin_checkbox = QtWidgets.QCheckBox("置顶")
        self.pin_checkbox.stateChanged.connect(self.toggle_stay_on_top)
        bottom_layout.addWidget(self.pin_checkbox)

        refresh_btn = QtWidgets.QPushButton("刷新")
        refresh_btn.clicked.connect(self.refresh_from_selection)
        bottom_layout.addWidget(refresh_btn)

        apply_btn = QtWidgets.QPushButton("应用权重")
        apply_btn.clicked.connect(self.apply_weights)
        bottom_layout.addWidget(apply_btn)

        cancel_btn = QtWidgets.QPushButton("取消")
        cancel_btn.clicked.connect(self.close)
        bottom_layout.addWidget(cancel_btn)

        main_layout.addLayout(bottom_layout)

    def clear_table(self):
        self.table.clear()
        self.table.setRowCount(0)
        self.table.setColumnCount(0)
        self.spinbox_matrix = []

    def refresh_from_selection(self):
        self.clear_table()
        self.skin_cluster = None
        self.components = []
        self.influences = []

        sel = cmds.ls(selection=True, flatten=True)
        if not sel:
            self.info_label.setText("未选择任何顶点")
            self.global_sum_label.setText("")
            return

        verts = [comp for comp in sel if ".vtx[" in comp]
        if not verts:
            self.info_label.setText("选择中无顶点组件")
            return

        meshes = set()
        for v in verts:
            mesh = v.split(".")[0]
            meshes.add(mesh)
        if len(meshes) > 1:
            QtWidgets.QMessageBox.warning(self, "错误", "请只选择单个网格上的顶点！")
            self.info_label.setText("多个网格的顶点被选中")
            return
        mesh = meshes.pop()

        skins = cmds.ls(cmds.listHistory(mesh), type="skinCluster")
        if not skins:
            QtWidgets.QMessageBox.warning(self, "错误", "所选网格没有绑定蒙皮(skinCluster)。")
            self.info_label.setText("未找到 skinCluster")
            return
        self.skin_cluster = skins[0]
        self.components = verts
        self.info_label.setText(f"当前蒙皮: {self.skin_cluster} | 顶点数: {len(verts)}")

        try:
            all_infs = cmds.skinCluster(self.skin_cluster, query=True, influence=True)
        except Exception as e:
            QtWidgets.QMessageBox.warning(self, "错误", f"无法读取影响列表:\n{str(e)}")
            return

        vertex_weights_data = []
        active_inf_set = set()

        for v in self.components:
            try:
                weights = cmds.skinPercent(self.skin_cluster, v, query=True, value=True)
            except Exception as e:
                QtWidgets.QMessageBox.warning(self, "错误", f"读取顶点 {v} 权重失败:\n{str(e)}")
                return
            inf_weight = {inf: w for inf, w in zip(all_infs, weights) if abs(w) > 1e-5}
            active_inf_set.update(inf_weight.keys())
            vertex_weights_data.append((v, inf_weight))

        self.influences = [inf for inf in all_infs if inf in active_inf_set]

        if not self.influences:
            QtWidgets.QMessageBox.information(self, "提示", "所选顶点没有任何非零权重的骨骼。")
            self.info_label.setText("没有有效权重")
            return

        row_count = len(self.components)
        col_count = 1 + len(self.influences) + 1
        self.table.setRowCount(row_count)
        self.table.setColumnCount(col_count)

        header_labels = ["顶点"] + self.influences + ["总和"]
        self.table.setHorizontalHeaderLabels(header_labels)

        self.spinbox_matrix = []
        for row_idx, (v, inf_w) in enumerate(vertex_weights_data):
            name_item = QtWidgets.QTableWidgetItem(v)
            name_item.setFlags(name_item.flags() & ~QtCore.Qt.ItemIsEditable)
            self.table.setItem(row_idx, 0, name_item)

            row_spins = []
            for col_idx, inf in enumerate(self.influences):
                weight = inf_w.get(inf, 0.0)
                spin = QtWidgets.QDoubleSpinBox()
                spin.setRange(0.0, 1.0)
                spin.setDecimals(3)
                spin.setSingleStep(0.001)
                # 直接使用原始浮点权重，不再 round，保留内部全精度
                spin.setValue(weight)
                spin.setButtonSymbols(QtWidgets.QAbstractSpinBox.NoButtons)
                spin.valueChanged.connect(self.update_sums)
                self.table.setCellWidget(row_idx, col_idx + 1, spin)
                row_spins.append(spin)
            self.spinbox_matrix.append(row_spins)

            sum_label = QtWidgets.QLabel()
            sum_label.setAlignment(QtCore.Qt.AlignCenter)
            self.table.setCellWidget(row_idx, col_count - 1, sum_label)

        self.table.resizeColumnsToContents()
        self.update_sums()

    def update_sums(self):
        if not self.spinbox_matrix:
            self.global_sum_label.setText("")
            return

        all_ok = True
        for row_idx, row_spins in enumerate(self.spinbox_matrix):
            total = sum(spin.value() for spin in row_spins)
            sum_label = self.table.cellWidget(row_idx, self.table.columnCount() - 1)
            if isinstance(sum_label, QtWidgets.QLabel):
                sum_label.setText(f"{total:.3f}")
                if abs(total - 1.0) < 1e-5:
                    sum_label.setStyleSheet("color: green; font-weight: bold;")
                else:
                    sum_label.setStyleSheet("color: red; font-weight: bold;")
                    all_ok = False

        if all_ok:
            self.global_sum_label.setText("所有顶点权重总和均为 1.000")
            self.global_sum_label.setStyleSheet("color: green; font-weight: bold;")
        else:
            self.global_sum_label.setText("存在顶点权重总和不等于 1.000")
            self.global_sum_label.setStyleSheet("color: red; font-weight: bold;")

    def apply_to_selected_cells(self):
        if not self.spinbox_matrix:
            return

        value = self.batch_spinbox.value()
        indexes = self.table.selectionModel().selectedIndexes()

        for idx in indexes:
            row = idx.row()
            col = idx.column()
            if 0 < col <= len(self.influences):
                spin = self.table.cellWidget(row, col)
                if isinstance(spin, QtWidgets.QDoubleSpinBox):
                    # 直接赋值，不再 round，让 spinbox 自身管理精度
                    spin.setValue(value)

        self.update_sums()

    def apply_weights(self):
        if not self.skin_cluster or not self.components:
            QtWidgets.QMessageBox.warning(self, "错误", "没有有效的蒙皮或顶点数据。")
            return

        invalid_rows = []
        for row_idx, row_spins in enumerate(self.spinbox_matrix):
            total = sum(spin.value() for spin in row_spins)
            if abs(total - 1.0) > 1e-5:
                invalid_rows.append(f"{self.components[row_idx]} (总和={total:.3f})")

        if invalid_rows:
            msg = "以下顶点的权重总和不等于 1.0，请修正：\n" + "\n".join(invalid_rows)
            QtWidgets.QMessageBox.warning(self, "权重总和错误", msg)
            return

        success_count = 0
        for row_idx, row_spins in enumerate(self.spinbox_matrix):
            weights = [spin.value() for spin in row_spins]
            transform_value = list(zip(self.influences, weights))
            try:
                cmds.skinPercent(self.skin_cluster, self.components[row_idx], transformValue=transform_value)
                success_count += 1
            except Exception as e:
                QtWidgets.QMessageBox.warning(self, "错误", f"应用顶点 {self.components[row_idx]} 失败:\n{str(e)}")
                return

        QtWidgets.QMessageBox.information(self, "成功", f"已成功更新 {success_count} 个顶点的权重。")

    def toggle_stay_on_top(self, state):
        # 确保最小化、最大化按钮始终存在
        flags = self.windowFlags() | QtCore.Qt.WindowMinimizeButtonHint | QtCore.Qt.WindowMaximizeButtonHint
        if state:
            flags |= QtCore.Qt.WindowStaysOnTopHint
        else:
            flags &= ~QtCore.Qt.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.show()


def get_maya_main_window():
    for widget in QtWidgets.QApplication.topLevelWidgets():
        if widget.objectName() == "MayaWindow":
            return widget
    return None


def show():
    global vertex_weight_editor
    try:
        vertex_weight_editor.close()
    except:
        pass
    parent = get_maya_main_window()
    vertex_weight_editor = VertexWeightEditor(parent)
    vertex_weight_editor.show()


if __name__ == "__main__":
    show()