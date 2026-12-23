extends CharacterBody2D

var size := Vector2(96, 110)
var carrying := false

@onready var sprite: AnimatedSprite2D = $AnimatedSprite2D
@onready var parcel_sprite: Sprite2D = $CarriedParcel


func update_carry_position(parcel: Dictionary) -> void:
	if is_instance_valid(parcel_sprite):
		parcel_sprite.visible = carrying
		parcel_sprite.modulate = _parcel_color(parcel)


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
