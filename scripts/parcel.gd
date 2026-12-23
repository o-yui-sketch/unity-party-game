extends Node2D

var size := Vector2(96, 78)

@onready var sprite: Sprite2D = $Sprite
@onready var shape_label: Label = $ShapeLabel
@onready var mark_label: Label = $MarkLabel


func set_parcel(parcel: Dictionary) -> void:
	sprite.modulate = _parcel_color(parcel)
	shape_label.text = str(parcel.get("shape", ""))
	mark_label.text = str(parcel.get("mark", ""))


func _parcel_color(parcel: Dictionary) -> Color:
	match parcel.get("color", ""):
		"赤":
			return Color("#e08a78")
		"青":
			return Color("#75aeca")
		"黄":
			return Color("#e3c66b")
		_:
			return Color.WHITE
