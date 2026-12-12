# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
# h/t Hans Scharler — inspired by CheerLights Live / Dial-Up Dusk.
extends Node3D

# Original synthetic comparison only: no MQTT, credentials or physical actions.
var lamp: OmniLight3D
var bulb: MeshInstance3D
var ball: RigidBody3D
var frame := 0
var elapsed := 0.0
var lamp_on := true
var previous_height := 2.2
var previous_vertical_speed := 0.0
var bounce_count := 0
var started_usec := 0


func material(color: Color) -> StandardMaterial3D:
	var result := StandardMaterial3D.new()
	result.albedo_color = color
	result.roughness = 0.85
	return result


func block(size: Vector3, position_in_room: Vector3, color: Color, solid := false) -> MeshInstance3D:
	var mesh := MeshInstance3D.new()
	var geometry := BoxMesh.new()
	geometry.size = size
	mesh.mesh = geometry
	mesh.material_override = material(color)
	var parent: Node3D = self
	if solid:
		var body := StaticBody3D.new()
		var shape := CollisionShape3D.new()
		var bounds := BoxShape3D.new()
		bounds.size = size
		shape.shape = bounds
		body.add_child(shape)
		add_child(body)
		body.position = position_in_room
		parent = body
	parent.add_child(mesh)
	if not solid:
		mesh.position = position_in_room
	return mesh


func _ready() -> void:
	started_usec = Time.get_ticks_usec()
	var environment := WorldEnvironment.new()
	var settings := Environment.new()
	settings.background_mode = Environment.BG_COLOR
	settings.background_color = Color("242a36")
	settings.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	settings.ambient_light_color = Color("b9c9e6")
	settings.ambient_light_energy = 0.22
	environment.environment = settings
	add_child(environment)
	var daylight := DirectionalLight3D.new()
	daylight.rotation_degrees = Vector3(-45, -25, 0)
	daylight.light_color = Color("b8d5ef")
	daylight.light_energy = 0.55
	daylight.shadow_enabled = true
	add_child(daylight)
	block(Vector3(5, 0.15, 4), Vector3(0, -0.075, 0), Color("a49179"), true)
	block(Vector3(5, 2.7, 0.15), Vector3(0, 1.35, -2), Color("e4dfd2"), true)
	block(Vector3(0.15, 2.7, 4), Vector3(-2.5, 1.35, 0), Color("e4dfd2"), true)
	var fabric := Color("c4c6c1")
	var seat := Color("e5e3d9")
	block(Vector3(2.35, 0.33, 0.9), Vector3(-0.9, 0.3, -1.05), fabric, true)
	block(Vector3(2.3, 0.62, 0.22), Vector3(-0.9, 0.72, -1.41), fabric, true)
	for x in [-1.12, 1.12]:
		block(Vector3(0.19, 0.62, 0.92), Vector3(-0.9 + x, 0.51, -1.05), seat, true)
	for x in [-0.7, 0.0, 0.7]:
		block(Vector3(0.65, 0.16, 0.66), Vector3(-0.9 + x, 0.54, -1.05), seat)
	# Bare seats: no invented throw. Rotated pillow lower corner rests on seat.
	for row in [[-0.65, 0.48, 0.12, seat], [0.45, 0.43, -0.16, Color("606866")]]:
		var angle: float = row[2]
		var width: float = row[1]
		var half_height: float = (0.43 * cos(angle) + width * absf(sin(angle))) / 2.0
		var pillow := block(Vector3(width, 0.43, 0.16), Vector3(-0.9 + row[0], 0.622 + half_height, -1.19), row[3])
		pillow.rotation.z = angle
	block(Vector3(0.35, 0.05, 0.35), Vector3(1.15, 0.025, -1.25), Color("373b39"))
	block(Vector3(0.035, 1.65, 0.035), Vector3(1.15, 0.85, -1.25), Color("454b48"))
	bulb = block(Vector3(0.38, 0.28, 0.38), Vector3(1.15, 1.72, -1.25), Color("f6dfb1"))
	lamp = OmniLight3D.new()
	lamp.position = Vector3(1.15, 1.52, -1.25)
	lamp.light_color = Color("ffce86")
	lamp.light_energy = 3.5
	lamp.omni_range = 5.0
	lamp.shadow_enabled = true
	add_child(lamp)
	ball = RigidBody3D.new()
	ball.mass = 0.5
	ball.position = Vector3(1.0, 2.2, 0.35)
	var physics := PhysicsMaterial.new()
	physics.bounce = 0.65
	physics.friction = 0.6
	ball.physics_material_override = physics
	var collision := CollisionShape3D.new()
	var sphere := SphereShape3D.new()
	sphere.radius = 0.18
	collision.shape = sphere
	ball.add_child(collision)
	var visible_ball := MeshInstance3D.new()
	var geometry := SphereMesh.new()
	geometry.radius = 0.18
	geometry.height = 0.36
	visible_ball.mesh = geometry
	visible_ball.material_override = material(Color("bf5247"))
	ball.add_child(visible_ball)
	add_child(ball)
	ball.linear_velocity = Vector3(-0.4, 0, 0.13)
	var camera := Camera3D.new()
	camera.position = Vector3(4.0, 3.1, 5.0)
	camera.fov = 52.0
	add_child(camera)
	camera.look_at(Vector3(-0.35, 0.75, -0.55))
	camera.current = true
	var canvas := CanvasLayer.new()
	var credit := Label.new()
	credit.text = "GODOT COMPARISON · synthetic scene · h/t Hans Scharler — CheerLights Live"
	credit.position = Vector2(30, 1035)
	credit.add_theme_font_size_override("font_size", 22)
	canvas.add_child(credit)
	add_child(canvas)
	print(JSON.stringify({"event": "scene_ready", "synthetic": true, "width": 1920, "height": 1080}))


func _process(delta: float) -> void:
	frame += 1
	elapsed += delta
	var desired_on := int(elapsed / 5.0) % 2 == 0
	if desired_on != lamp_on:
		lamp_on = desired_on
		lamp.visible = lamp_on
		bulb.material_override = material(Color("f6dfb1") if lamp_on else Color("aaa698"))
		print(JSON.stringify({"event": "lamp_fixture", "frame": frame, "on": lamp_on}))
	if frame % 20 == 0:
		print(JSON.stringify({"event": "frame_sample", "frame": frame,
			"elapsed_wall_seconds": (Time.get_ticks_usec() - started_usec) / 1000000.0,
			"simulation_seconds": elapsed, "lamp_on": lamp_on,
			"ball_y": ball.position.y, "bounces": bounce_count}))


func _physics_process(_delta: float) -> void:
	var speed := ball.linear_velocity.y
	if previous_vertical_speed < -0.1 and speed > 0.1 and previous_height < 0.5:
		bounce_count += 1
	previous_vertical_speed = speed
	previous_height = ball.position.y
