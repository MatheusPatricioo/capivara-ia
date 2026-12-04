class_name LowPolyParticles
extends RefCounted

## Builds a GPUParticles3D whose particles are tiny low-poly spheres, in the style of the
## world's props: flames, smoke and water drops. Settings holds the look; build() returns
## the emitter switched off, for the caller to add to the scene and start.


## Everything that changes from one effect to another. The defaults make a white puff.
class Settings:
	var amount: int = 24
	var lifetime: float = 1.0
	var one_shot: bool = false
	## 0 spreads the particles over the lifetime; 1 throws them all at once.
	var explosiveness: float = 0.0
	var sphere_radius: float = 0.05
	## The particle color over its life, evenly spaced: the last one usually fades out.
	var colors: PackedColorArray = PackedColorArray([Color.WHITE, Color(1.0, 1.0, 1.0, 0.0)])
	## Half the size of the box the particles start in; zero means a single point.
	var emission_box_extents: Vector3 = Vector3.ZERO
	## In the emitter's own space, so the effect turns with its node.
	var direction: Vector3 = Vector3.UP
	var spread_degrees: float = 15.0
	var min_speed: float = 0.5
	var max_speed: float = 1.0
	var gravity: Vector3 = Vector3(0.0, -9.8, 0.0)
	var min_scale: float = 1.0
	var max_scale: float = 1.0
	## Shrinks each particle to nothing by the end of its life.
	var shrinks: bool = true


static func build(emitter_name: String, settings: Settings) -> GPUParticles3D:
	var emitter: GPUParticles3D = GPUParticles3D.new()
	emitter.name = emitter_name
	emitter.amount = settings.amount
	emitter.lifetime = settings.lifetime
	emitter.one_shot = settings.one_shot
	emitter.explosiveness = settings.explosiveness
	emitter.emitting = false
	emitter.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	emitter.process_material = _process_material(settings)
	emitter.draw_pass_1 = _sphere(settings.sphere_radius)
	return emitter


static func _process_material(settings: Settings) -> ParticleProcessMaterial:
	var process: ParticleProcessMaterial = ParticleProcessMaterial.new()
	if settings.emission_box_extents != Vector3.ZERO:
		process.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
		process.emission_box_extents = settings.emission_box_extents
	process.direction = settings.direction
	process.spread = settings.spread_degrees
	process.initial_velocity_min = settings.min_speed
	process.initial_velocity_max = settings.max_speed
	process.gravity = settings.gravity
	process.scale_min = settings.min_scale
	process.scale_max = settings.max_scale
	process.color_ramp = _color_ramp(settings.colors)
	if settings.shrinks:
		process.scale_curve = _shrink_curve()
	return process


## Unshaded, so flames glow and drops stay bright at night; the vertex color carries the ramp.
static func _sphere(radius: float) -> SphereMesh:
	var material: StandardMaterial3D = StandardMaterial3D.new()
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.vertex_color_use_as_albedo = true
	material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	var sphere: SphereMesh = SphereMesh.new()
	sphere.radius = radius
	sphere.height = radius * 2.0
	sphere.radial_segments = 6
	sphere.rings = 3
	sphere.material = material
	return sphere


static func _color_ramp(colors: PackedColorArray) -> GradientTexture1D:
	var offsets: PackedFloat32Array = PackedFloat32Array()
	var last_index: int = maxi(colors.size() - 1, 1)
	for color_index: int in colors.size():
		offsets.append(float(color_index) / last_index)
	var gradient: Gradient = Gradient.new()
	gradient.offsets = offsets
	gradient.colors = colors
	var ramp: GradientTexture1D = GradientTexture1D.new()
	ramp.gradient = gradient
	return ramp


static func _shrink_curve() -> CurveTexture:
	var curve: Curve = Curve.new()
	curve.add_point(Vector2(0.0, 1.0))
	curve.add_point(Vector2(1.0, 0.0))
	var curve_texture: CurveTexture = CurveTexture.new()
	curve_texture.curve = curve
	return curve_texture
