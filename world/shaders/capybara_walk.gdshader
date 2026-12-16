// The capybara's skin, with legs that walk. The model is one mesh with no skeleton, so the
// legs are moved here, vertex by vertex: every vertex below her belly belongs to one of the
// four legs and swings around that leg's hip, like a pendulum. The legs move in diagonal
// pairs (front left with back right), the trot of four-legged animals, and a foot lifts a
// little while it swings forward. CapybaraBodyAnimation sends the step phase and how
// strongly she walks every frame. All positions are in the model's own space: y up, her
// head at +x, her left at +z.
shader_type spatial;
render_mode diffuse_lambert_wrap, specular_disabled;

uniform sampler2D albedo_texture : source_color, filter_linear_mipmap;
uniform vec4 albedo_color : source_color = vec4(1.0);
// A little of her own color added to the light, so the side away from the sun shows brown
// instead of turning black: 0 is fully lit by the scene, 1 is flat like an unshaded material.
uniform float self_light : hint_range(0.0, 1.0) = 0.45;

// Where she is in her step cycle, in radians (0 to TAU), and 0 standing to 1 walking.
uniform float step_phase = 0.0;
uniform float gait_strength = 0.0;

// How far a leg swings to each side, and how high a foot lifts while it swings forward.
uniform float swing_degrees = 28.0;
uniform float lift_height = 0.025;

// The legs: below leg_bottom_y a vertex is all leg, above leg_top_y all belly, with a soft
// blend between (her belly starts at about -0.274). Each leg turns around a hip at hip_y,
// inside her body, above the front or back feet.
uniform float hip_y = -0.24;
uniform float leg_top_y = -0.25;
uniform float leg_bottom_y = -0.29;
uniform float sole_y = -0.352;
uniform float front_hip_x = 0.184;
uniform float back_hip_x = -0.255;
// Horizontal reach of a leg around its hip: the belly between the legs stays still.
uniform float foot_inner_radius = 0.07;
uniform float foot_outer_radius = 0.11;

// Her head bends down at the neck by head_droop_degrees (sad, or crying standing): the
// part ahead of neck_x turns around the neck, fully from neck_x + neck_blend on, while
// the body and the legs stay where they are, so every foot stays on the ground.
// CapybaraBodyAnimation sets the neck (NECK_X...) and does the same math in bent_by_head().
uniform float head_droop_degrees = 0.0;
// Lying on her side (0 standing, 1 lying), the legs fold up against her belly instead of
// sticking straight out sideways: the model has no joints to bend them.
uniform float legs_tucked = 0.0;
// Only the front or only the back legs folded (0 to 1): crouching, sitting, stretching.
uniform float front_legs_tucked = 0.0;
uniform float back_legs_tucked = 0.0;
// Lying on her back, the legs paddle in the air on their own, each a little out of step.
uniform float paddle_strength = 0.0;
uniform float paddle_speed = 14.0;
// Her head tilts sideways (degrees), turning around the line along her neck.
uniform float head_tilt_degrees = 0.0;
// Her head turns to her left (positive) or right, in degrees, around her neck.
uniform float head_turn_degrees = 0.0;
// Turning and tilting move only her head: ahead of head_turn_x and above her chin
// (head_low_y), so her chest and the tops of her front legs, right under it, stay put.
uniform float head_turn_x = 0.15;
uniform float head_low_y = -0.2;
uniform float head_full_y = -0.08;
uniform float neck_x = 0.0;
uniform float neck_y = -0.1;
uniform float neck_blend = 0.15;

vec2 rotate_around(vec2 point, vec2 pivot, float angle) {
	vec2 offset = point - pivot;
	return pivot + vec2(
		offset.x * cos(angle) - offset.y * sin(angle),
		offset.x * sin(angle) + offset.y * cos(angle)
	);
}

void vertex() {
	bool is_front = VERTEX.x > (front_hip_x + back_hip_x) * 0.5;
	bool is_left = VERTEX.z > 0.0;
	float hip_x = is_front ? front_hip_x : back_hip_x;

	float below_belly = 1.0 - smoothstep(leg_bottom_y, leg_top_y, VERTEX.y);
	float near_leg = 1.0 - smoothstep(foot_inner_radius, foot_outer_radius, abs(VERTEX.x - hip_x));
	float leg_weight = below_belly * near_leg * gait_strength;

	// Front left and back right step together; the other pair half a cycle later.
	float leg_phase = step_phase + (is_front == is_left ? 0.0 : PI);
	// The foot is ahead of the hip by sin(phase): it moves forward while cos(phase) > 0
	// (swinging through the air) and backward while it pushes against the ground.
	float swing_angle = radians(swing_degrees) * sin(leg_phase) * leg_weight;
	float paddle_phase = TIME * paddle_speed + (is_front ? 0.0 : 1.7) + (is_left ? 0.0 : 2.9);
	swing_angle += radians(swing_degrees) * sin(paddle_phase) * below_belly * near_leg * paddle_strength;
	float depth = clamp((hip_y - VERTEX.y) / (hip_y - sole_y), 0.0, 1.0);
	float lift = max(cos(leg_phase), 0.0) * lift_height * leg_weight * depth;

	VERTEX.xy = rotate_around(VERTEX.xy, vec2(hip_x, hip_y), swing_angle) + vec2(0.0, lift);
	NORMAL.xy = rotate_around(NORMAL.xy, vec2(0.0), swing_angle);

	float tucked = max(legs_tucked, is_front ? front_legs_tucked : back_legs_tucked);
	VERTEX.y = mix(VERTEX.y, max(VERTEX.y, leg_top_y), tucked * below_belly);

	// Forward is +x here: a negative angle takes the snout down. The legs are left out.
	float head_weight = smoothstep(neck_x, neck_x + neck_blend, VERTEX.x)
		* smoothstep(leg_bottom_y, leg_top_y, VERTEX.y);
	float turn_weight = smoothstep(head_turn_x, head_turn_x + neck_blend, VERTEX.x)
		* smoothstep(head_low_y, head_full_y, VERTEX.y);
	float turn_angle = radians(head_turn_degrees) * turn_weight;
	VERTEX.xz = rotate_around(VERTEX.xz, vec2(head_turn_x, 0.0), turn_angle);
	NORMAL.xz = rotate_around(NORMAL.xz, vec2(0.0), turn_angle);
	float tilt_angle = radians(head_tilt_degrees) * turn_weight;
	VERTEX.zy = rotate_around(VERTEX.zy, vec2(0.0, neck_y), tilt_angle);
	NORMAL.zy = rotate_around(NORMAL.zy, vec2(0.0), tilt_angle);
	float head_angle = -radians(head_droop_degrees) * head_weight;
	VERTEX.xy = rotate_around(VERTEX.xy, vec2(neck_x, neck_y), head_angle);
	NORMAL.xy = rotate_around(NORMAL.xy, vec2(0.0), head_angle);
}

void fragment() {
	vec3 skin = texture(albedo_texture, UV).rgb * albedo_color.rgb;
	ALBEDO = skin;
	EMISSION = skin * self_light;
	ROUGHNESS = 1.0;
}
