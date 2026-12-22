extends Control

const ParcelRules = preload("res://scripts/parcel_rules.gd")
const MAX_PARCELS := 8
const MAX_MISTAKES := 3
const BELT_SPEED := 80.0
const WORKER_SPEED := 250.0
const PICKUP_RADIUS := 76.0
const STATION_RADIUS := 108.0
const NEXT_PARCEL_DELAY := 0.8

const ATTRIBUTE_VALUES: Dictionary = {
	"color": ["赤", "青", "黄"],
	"shape": ["丸", "四角", "三角"],
	"mark": ["星", "月", "無印"],
	"weight": ["軽い", "普通", "重い"],
}

const RULE_POOL: Array[Dictionary] = [
	{"feature": "color", "value": "赤", "display": "赤い荷物"},
	{"feature": "color", "value": "青", "display": "青い荷物"},
	{"feature": "color", "value": "黄", "display": "黄色い荷物"},
	{"feature": "shape", "value": "丸", "display": "丸い荷物"},
	{"feature": "shape", "value": "四角", "display": "四角い荷物"},
	{"feature": "shape", "value": "三角", "display": "三角の荷物"},
	{"feature": "mark", "value": "星", "display": "星印の荷物"},
	{"feature": "mark", "value": "月", "display": "月印の荷物"},
	{"feature": "mark", "value": "無印", "display": "印のない荷物"},
	{"feature": "weight", "value": "軽い", "display": "軽い荷物"},
	{"feature": "weight", "value": "普通", "display": "普通の重さの荷物"},
	{"feature": "weight", "value": "重い", "display": "重い荷物"},
]

const INK := Color("#edf1ed")
const MUTED := Color("#9aaeb5")
const PANEL := Color("#1b2b34")
const PANEL_DARK := Color("#15232b")
const ACCENT := Color("#e5b35c")
const GREEN := Color("#4c987d")
const RED := Color("#aa5d57")

var _rng := RandomNumberGenerator.new()
var _player_count := 2
var _rules: Array[Dictionary] = []
var _parcels: Array[Dictionary] = []
var _current_parcel: Dictionary = {}
var _resolved_count := 0
var _mistakes := 0
var _phase := "playing"
var _feedback_message := ""
var _feed_timer := 0.0
var _has_active_parcel := false
var _is_carrying := false
var _reset_worker_on_layout := true
var _belt_offset := 0.0

var _status_label: Label
var _rule_cards: HBoxContainer
var _playfield: Control
var _belt: ColorRect
var _belt_markers: Array[ColorRect] = []
var _hold_zone: Panel
var _ship_zone: Panel
var _parcel_card: Panel
var _parcel_number_label: Label
var _parcel_features_label: Label
var _worker: Control
var _feedback_label: Label


func _ready() -> void:
	_rng.randomize()
	_build_ui()
	_start_game()


func _notification(what: int) -> void:
	if what == NOTIFICATION_RESIZED and is_instance_valid(_playfield):
		call_deferred("_layout_playfield")


func _process(delta: float) -> void:
	_animate_belt(delta)

	if _phase == "feedback":
		_feed_timer -= delta
		if _feed_timer <= 0.0:
			_spawn_next_parcel()
		return
	if _phase != "playing":
		return

	var direction := _movement_input()
	if direction != Vector2.ZERO:
		_move_worker(direction, delta)

	if not _has_active_parcel:
		return
	if _is_carrying:
		_parcel_card.position = _carried_parcel_position()
		return

	_parcel_card.position.x += BELT_SPEED * delta
	if _parcel_card.position.x >= _playfield.size.x:
		_miss_current_parcel()


func _input(event: InputEvent) -> void:
	if not event is InputEventKey or _phase != "playing":
		return
	var key_event := event as InputEventKey
	if not key_event.pressed or key_event.echo:
		return

	var key := key_event.physical_keycode
	if key == KEY_NONE:
		key = key_event.keycode
	match key:
		KEY_SPACE, KEY_ENTER, KEY_KP_ENTER:
			_interact()
		KEY_X:
			_discard_to_hold()
		_:
			return
	get_viewport().set_input_as_handled()


func _movement_input() -> Vector2:
	var direction := Vector2.ZERO
	if Input.is_key_pressed(KEY_A) or Input.is_key_pressed(KEY_LEFT):
		direction.x -= 1.0
	if Input.is_key_pressed(KEY_D) or Input.is_key_pressed(KEY_RIGHT):
		direction.x += 1.0
	if Input.is_key_pressed(KEY_W) or Input.is_key_pressed(KEY_UP):
		direction.y -= 1.0
	if Input.is_key_pressed(KEY_S) or Input.is_key_pressed(KEY_DOWN):
		direction.y += 1.0
	return direction.normalized()


func _move_worker(direction: Vector2, delta: float) -> void:
	if not is_instance_valid(_worker):
		return
	_worker.position += direction.normalized() * WORKER_SPEED * delta
	var maximum := _playfield.size - _worker.size
	_worker.position = _worker.position.clamp(Vector2.ZERO, maximum)


func _interact() -> void:
	if not _has_active_parcel:
		_show_feedback("次の荷物がベルトに流れてくるのを待ってください。", MUTED)
		return

	if not _is_carrying:
		if _distance_between(_worker, _parcel_card) <= PICKUP_RADIUS:
			_is_carrying = true
			_show_feedback("荷物を持ちました。発送または保留エリアへ運んでください。", ACCENT)
		else:
			_show_feedback("荷物の近くまで移動してSpaceで拾ってください。", MUTED)
		return

	var hold_distance := _distance_to_zone(_hold_zone)
	var ship_distance := _distance_to_zone(_ship_zone)
	if hold_distance <= STATION_RADIUS and hold_distance <= ship_distance:
		_resolve_parcel(false)
	elif ship_distance <= STATION_RADIUS:
		_resolve_parcel(true)
	else:
		_show_feedback("荷物を持ったまま発送／保留エリアまで運んでください。", MUTED)


func _discard_to_hold() -> void:
	if not _is_carrying:
		_show_feedback("荷物を持ってから、保留エリアでXを押してください。", MUTED)
		return
	if _distance_to_zone(_hold_zone) > STATION_RADIUS:
		_show_feedback("捨てるには保留エリアまで運んでください。", MUTED)
		return
	_resolve_parcel(false)


func _resolve_parcel(ship: bool) -> void:
	if not _has_active_parcel or not _is_carrying:
		return
	var expected_ship: bool = ParcelRules.should_dispatch(_current_parcel, _rules)
	var correct := ship == expected_ship
	var expected_text := "発送" if expected_ship else "保留"
	var message := (
		"正解！「%s」に仕分けました。" % expected_text
		if correct
		else "誤仕分けです。正解は「%s」でした。" % expected_text
	)
	_finish_parcel(correct, message)


func _miss_current_parcel() -> void:
	if not _has_active_parcel or _is_carrying:
		return
	_finish_parcel(false, "荷物がベルトの右端を通過しました。ミスです。")


func _finish_parcel(correct: bool, message: String) -> void:
	_has_active_parcel = false
	_is_carrying = false
	_resolved_count += 1
	if not correct:
		_mistakes += 1
	_parcel_card.visible = false

	if _mistakes >= MAX_MISTAKES:
		_phase = "failed"
		_feedback_message = message + "\nミスが3回になりました。"
	elif _resolved_count >= MAX_PARCELS:
		_phase = "completed"
		_feedback_message = "8個の荷物を処理しました。仕分け完了！"
	else:
		_phase = "feedback"
		_feed_timer = NEXT_PARCEL_DELAY
		_feedback_message = message
	_refresh_ui()


func _spawn_next_parcel() -> void:
	if _resolved_count >= MAX_PARCELS:
		return
	_current_parcel = _parcels[_resolved_count]
	_parcel_number_label.text = "荷物 #%02d" % (_resolved_count + 1)
	_parcel_features_label.text = _parcel_description(_current_parcel)
	_parcel_card.position = Vector2(-_parcel_card.size.x, _belt.position.y + (_belt.size.y - _parcel_card.size.y) / 2.0)
	_parcel_card.visible = true
	_has_active_parcel = true
	_is_carrying = false
	_phase = "playing"
	_show_feedback("ベルトから荷物が流れてきます。近づいて拾ってください。", MUTED)
	_update_status()


func _carried_parcel_position() -> Vector2:
	return Vector2(
		_worker.position.x + (_worker.size.x - _parcel_card.size.x) / 2.0,
		maxf(0.0, _worker.position.y - _parcel_card.size.y - 4.0)
	)


func _distance_between(first: Control, second: Control) -> float:
	var first_center := first.position + first.size / 2.0
	var second_center := second.position + second.size / 2.0
	return first_center.distance_to(second_center)


func _distance_to_zone(zone: Control) -> float:
	return _distance_between(_worker, zone)


func _animate_belt(delta: float) -> void:
	if _playfield.size.x <= 0.0:
		return
	_belt_offset = fposmod(_belt_offset + BELT_SPEED * delta, _playfield.size.x)
	for index in range(_belt_markers.size()):
		_belt_markers[index].position.x = fposmod(index * 92.0 + _belt_offset, _playfield.size.x)


func _layout_playfield() -> void:
	if not is_instance_valid(_playfield) or _playfield.size.x <= 0.0 or _playfield.size.y <= 0.0:
		return

	var width := _playfield.size.x
	var height := _playfield.size.y
	_belt.position = Vector2(0, 34)
	_belt.size = Vector2(width, 82)
	for marker in _belt_markers:
		marker.size.y = _belt.size.y - 18.0
		marker.position.y = _belt.position.y + 9.0

	_hold_zone.position = Vector2(16, height - _hold_zone.size.y - 12)
	_ship_zone.position = Vector2(width - _ship_zone.size.x - 16, height - _ship_zone.size.y - 12)
	if _reset_worker_on_layout:
		_worker.position = Vector2((width - _worker.size.x) / 2.0, height - _worker.size.y - 20)
		_reset_worker_on_layout = false
	else:
		_worker.position = _worker.position.clamp(Vector2.ZERO, _playfield.size - _worker.size)

	if _has_active_parcel and not _is_carrying:
		_parcel_card.position.y = _belt.position.y + (_belt.size.y - _parcel_card.size.y) / 2.0
	elif _is_carrying:
		_parcel_card.position = _carried_parcel_position()


func _start_game() -> void:
	_resolved_count = 0
	_mistakes = 0
	_phase = "playing"
	_feedback_message = ""
	_feed_timer = 0.0
	_has_active_parcel = false
	_is_carrying = false
	_reset_worker_on_layout = true
	_assign_rules()
	_create_parcels()
	_parcel_card.visible = false
	_layout_playfield()
	_spawn_next_parcel()
	_refresh_ui()


func _assign_rules() -> void:
	_rules.clear()
	var available: Array[Dictionary] = RULE_POOL.duplicate(true)
	var features: Array[String] = []
	for rule in available:
		if not features.has(rule["feature"]):
			features.append(rule["feature"])
	features.shuffle()
	for index in range(_player_count):
		var feature: String = features[index]
		var values: Array = ATTRIBUTE_VALUES[feature]
		var value: String = values[_rng.randi_range(0, values.size() - 1)]
		for rule in available:
			if rule["feature"] == feature and rule["value"] == value:
				_rules.append(rule)
				break


func _create_parcels() -> void:
	_parcels.clear()
	for index in range(MAX_PARCELS):
		var parcel := _random_parcel()
		if index < 2:
			for rule in _rules:
				parcel[rule["feature"]] = rule["value"]
		else:
			var rule: Dictionary = _rules[(index - 2) % _rules.size()]
			var alternatives: Array = ATTRIBUTE_VALUES[rule["feature"]].duplicate()
			alternatives.erase(rule["value"])
			parcel[rule["feature"]] = alternatives[_rng.randi_range(0, alternatives.size() - 1)]
		_parcels.append(parcel)


func _random_parcel() -> Dictionary:
	var parcel: Dictionary = {}
	for feature in ATTRIBUTE_VALUES:
		var values: Array = ATTRIBUTE_VALUES[feature]
		parcel[feature] = values[_rng.randi_range(0, values.size() - 1)]
	return parcel


func _parcel_description(parcel: Dictionary) -> String:
	return "%s・%s\n%s・%s" % [
		parcel["color"],
		parcel["shape"],
		parcel["mark"],
		parcel["weight"],
	]


func _refresh_ui() -> void:
	_update_status()
	for child in _rule_cards.get_children():
		child.queue_free()
	for index in range(_rules.size()):
		_add_rule_card(index, _rules[index])
	_feedback_label.text = _feedback_message
	_feedback_label.add_theme_color_override(
		"font_color",
		GREEN if _phase == "completed" else RED if _phase == "failed" else MUTED
	)


func _update_status() -> void:
	_status_label.text = "荷物 %d / %d    ミス %d / %d" % [
		_resolved_count,
		MAX_PARCELS,
		_mistakes,
		MAX_MISTAKES,
	]


func _add_rule_card(player_index: int, rule: Dictionary) -> void:
	var card := _make_panel(PANEL)
	card.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	card.custom_minimum_size = Vector2(0, 62)
	_rule_cards.add_child(card)
	var layout := VBoxContainer.new()
	layout.alignment = BoxContainer.ALIGNMENT_CENTER
	layout.add_theme_constant_override("separation", 2)
	card.add_child(layout)
	_add_label(layout, "プレイヤー %d" % (player_index + 1), 11, MUTED, true)
	_add_label(layout, rule["display"], 15, INK, true)


func _on_player_count_selected(count: int) -> void:
	if count != _player_count:
		_player_count = count
		_start_game()


func _show_feedback(message: String, color: Color) -> void:
	_feedback_message = message
	_feedback_label.text = message
	_feedback_label.add_theme_color_override("font_color", color)


func _build_ui() -> void:
	var background := ColorRect.new()
	background.color = Color("#101a20")
	background.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	background.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(background)

	var margin := MarginContainer.new()
	margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	margin.add_theme_constant_override("margin_left", 32)
	margin.add_theme_constant_override("margin_right", 32)
	margin.add_theme_constant_override("margin_top", 18)
	margin.add_theme_constant_override("margin_bottom", 18)
	add_child(margin)

	var page := VBoxContainer.new()
	page.add_theme_constant_override("separation", 8)
	margin.add_child(page)

	var header := HBoxContainer.new()
	header.add_theme_constant_override("separation", 24)
	page.add_child(header)
	var title_stack := VBoxContainer.new()
	title_stack.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	title_stack.add_theme_constant_override("separation", 2)
	header.add_child(title_stack)
	_add_label(title_stack, "へんてこ配送センター", 28, INK)
	_add_label(title_stack, "ベルトの荷物を運んで仕分けよう", 14, MUTED)
	_status_label = _add_label(header, "", 17, ACCENT)
	_status_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_status_label.autowrap_mode = TextServer.AUTOWRAP_OFF
	_status_label.custom_minimum_size = Vector2(240, 0)

	var rules_panel := _make_panel(PANEL_DARK)
	rules_panel.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
	page.add_child(rules_panel)
	var rules_layout := VBoxContainer.new()
	rules_layout.add_theme_constant_override("separation", 6)
	rules_panel.add_child(rules_layout)
	var player_row := HBoxContainer.new()
	player_row.add_theme_constant_override("separation", 8)
	rules_layout.add_child(player_row)
	var count_label := _add_label(player_row, "作業人数", 14, INK)
	count_label.autowrap_mode = TextServer.AUTOWRAP_OFF
	var count_row := HBoxContainer.new()
	count_row.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	count_row.add_theme_constant_override("separation", 6)
	player_row.add_child(count_row)
	for count in range(2, 5):
		var button := _make_button("%d人" % count, Color("#314650"))
		button.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
		button.custom_minimum_size = Vector2(70, 34)
		button.pressed.connect(_on_player_count_selected.bind(count))
		count_row.add_child(button)
	_add_label(rules_layout, "各プレイヤーの仕分け条件（ローカル試作では全員に表示）", 12, MUTED)
	_rule_cards = HBoxContainer.new()
	_rule_cards.add_theme_constant_override("separation", 8)
	rules_layout.add_child(_rule_cards)

	_playfield = Control.new()
	_playfield.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_playfield.custom_minimum_size = Vector2(0, 280)
	page.add_child(_playfield)

	var floor := ColorRect.new()
	floor.color = Color("#142129")
	floor.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	floor.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_playfield.add_child(floor)

	_belt = ColorRect.new()
	_belt.color = Color("#263b43")
	_belt.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_playfield.add_child(_belt)
	_belt_markers.clear()
	for index in range(14):
		var marker := ColorRect.new()
		marker.color = Color("#405760")
		marker.size = Vector2(5, 64)
		marker.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_playfield.add_child(marker)
		_belt_markers.append(marker)

	_hold_zone = _create_zone("保留エリア", "X / Space", Color("#7d9aa6"))
	_playfield.add_child(_hold_zone)
	_ship_zone = _create_zone("発送エリア", "Space", GREEN)
	_playfield.add_child(_ship_zone)
	_worker = _create_worker()
	_playfield.add_child(_worker)
	_parcel_card = _create_parcel_card()
	_playfield.add_child(_parcel_card)

	_add_label(
		page,
		"移動：WASD / 矢印　　Space：近くの荷物を拾う・エリアで置く　　X：保留に捨てる",
		12,
		MUTED,
		true
	)
	_feedback_label = _add_label(page, "", 15, MUTED, true)
	_feedback_label.custom_minimum_size = Vector2(0, 24)

	var footer := HBoxContainer.new()
	footer.add_theme_constant_override("separation", 12)
	page.add_child(footer)
	var note := _add_label(footer, "Photon未接続のローカル試作", 11, MUTED)
	note.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var restart_button := _make_button("最初から", Color("#314650"))
	restart_button.custom_minimum_size = Vector2(120, 36)
	restart_button.pressed.connect(_start_game)
	footer.add_child(restart_button)
	call_deferred("_layout_playfield")


func _create_zone(title: String, hint: String, accent: Color) -> Panel:
	var zone := Panel.new()
	zone.custom_minimum_size = Vector2(172, 82)
	zone.size = zone.custom_minimum_size
	zone.add_theme_stylebox_override("panel", _make_round_style(PANEL_DARK, accent, 10))
	zone.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var title_label := _add_label(zone, title, 17, accent, true)
	title_label.position = Vector2(0, 12)
	title_label.size = Vector2(172, 28)
	title_label.autowrap_mode = TextServer.AUTOWRAP_OFF
	var hint_label := _add_label(zone, hint, 11, MUTED, true)
	hint_label.position = Vector2(0, 43)
	hint_label.size = Vector2(172, 22)
	hint_label.autowrap_mode = TextServer.AUTOWRAP_OFF
	return zone


func _create_parcel_card() -> Panel:
	var card := Panel.new()
	card.custom_minimum_size = Vector2(146, 78)
	card.size = card.custom_minimum_size
	card.add_theme_stylebox_override("panel", _make_round_style(Color("#3a4b4d"), Color("#e5b35c"), 10))
	card.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_parcel_number_label = _add_label(card, "", 15, ACCENT, true)
	_parcel_number_label.position = Vector2(0, 7)
	_parcel_number_label.size = Vector2(146, 24)
	_parcel_number_label.autowrap_mode = TextServer.AUTOWRAP_OFF
	_parcel_features_label = _add_label(card, "", 12, INK, true)
	_parcel_features_label.position = Vector2(0, 31)
	_parcel_features_label.size = Vector2(146, 40)
	_parcel_features_label.autowrap_mode = TextServer.AUTOWRAP_OFF
	return card


func _create_worker() -> Control:
	var character := Control.new()
	character.custom_minimum_size = Vector2(64, 78)
	character.size = character.custom_minimum_size
	character.mouse_filter = Control.MOUSE_FILTER_IGNORE

	var shadow := ColorRect.new()
	shadow.position = Vector2(10, 65)
	shadow.size = Vector2(44, 8)
	shadow.color = Color(0.0, 0.0, 0.0, 0.25)
	shadow.mouse_filter = Control.MOUSE_FILTER_IGNORE
	character.add_child(shadow)

	var head := _make_panel(Color("#efc69a"))
	head.position = Vector2(21, 0)
	head.size = Vector2(22, 22)
	head.custom_minimum_size = head.size
	head.mouse_filter = Control.MOUSE_FILTER_IGNORE
	head.add_theme_stylebox_override("panel", _make_round_style(Color("#efc69a"), Color("#f8dfbe"), 12))
	character.add_child(head)

	var body := _make_panel(Color("#5e8ea0"))
	body.position = Vector2(13, 23)
	body.size = Vector2(38, 29)
	body.custom_minimum_size = body.size
	body.mouse_filter = Control.MOUSE_FILTER_IGNORE
	body.add_theme_stylebox_override("panel", _make_round_style(Color("#5e8ea0"), Color("#8ab4c2"), 8))
	character.add_child(body)

	var name_label := _add_label(character, "作業員", 10, INK, true)
	name_label.position = Vector2(0, 53)
	name_label.size = Vector2(64, 18)
	return character


func _make_panel(background: Color) -> PanelContainer:
	var panel := PanelContainer.new()
	panel.add_theme_stylebox_override("panel", _make_round_style(background, Color("#31434a"), 10))
	return panel


func _make_button(text: String, background: Color) -> Button:
	var button := Button.new()
	button.text = text
	button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	button.focus_mode = Control.FOCUS_ALL
	button.add_theme_font_size_override("font_size", 14)
	button.add_theme_color_override("font_color", INK)
	button.add_theme_stylebox_override("normal", _make_round_style(background, background, 8))
	button.add_theme_stylebox_override("hover", _make_round_style(background.lightened(0.12), ACCENT, 8))
	button.add_theme_stylebox_override("pressed", _make_round_style(background.darkened(0.12), background, 8))
	button.add_theme_stylebox_override("focus", _make_round_style(background, ACCENT, 8))
	return button


func _make_round_style(background: Color, border: Color, radius: int) -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = background
	style.border_color = border
	style.set_border_width_all(1)
	style.set_corner_radius_all(radius)
	style.content_margin_left = 10
	style.content_margin_top = 6
	style.content_margin_right = 10
	style.content_margin_bottom = 6
	return style


func _add_label(
	parent: Node,
	text: String,
	font_size: int,
	color: Color,
	centered: bool = false
) -> Label:
	var label := Label.new()
	label.text = text
	label.add_theme_font_size_override("font_size", font_size)
	label.add_theme_color_override("font_color", color)
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	if centered:
		label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	parent.add_child(label)
	return label
