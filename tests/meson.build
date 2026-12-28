catch2_dep = dependency('catch2-with-main', required: true)

srcdir = '../src'
unittest_src = []
foreach src : gamescope_core_src + ['Script/Script.cpp', 'convar_script.cpp']
	unittest_src += srcdir / src
endforeach

gamescope_tests = executable(
	'gamescope_tests',
	unittest_src + ['../src/color_helpers.cpp', 'test_color_helpers.cpp', 'test_convar.cpp', 'test_focus_placement.cpp', 'test_mangoapp_config.cpp', 'test_mangoapp_control.cpp', 'test_mode_list.cpp', 'test_present_timing_schedule.cpp', 'test_process.cpp', 'test_swapchain_wire.cpp', 'test_upscale.cpp', 'test_utils_commit_queue.cpp', 'test_utils_parsers.cpp', 'test_utils_string.cpp', 'test_utils_vblank_schedule.cpp', 'test_vrclient_detect.cpp'] + swapchain_client_src + limiter_client_src + [swapchain_server_header],
	include_directories: [srcdir, sol2_include],
	dependencies: [catch2_dep, luajit_dep, cap_dep, drm_dep, glm_dep, vulkan_dep, wlroots_dep, dep_wayland, wayland_server],
	cpp_args: gamescope_cpp_args,
)

reaper_test_helper = executable('reaper_test_helper', 'reaper_test_helper.cpp')

test('convar', gamescope_tests, args: ['[convar]'])
test('color_helpers', gamescope_tests, args: ['[color_helpers]'])
test('focus_placement', gamescope_tests, args: ['[focus_placement]'])
test('mangoapp_config', gamescope_tests, args: ['[mangoapp_config]'])
test('mangoapp_control', gamescope_tests, args: ['[mangoapp_control]'])
test('mode_list', gamescope_tests, args: ['[mode_list]'])
test('present_timing_schedule', gamescope_tests, args: ['[present_timing_schedule]'])
test('swapchain_wire', gamescope_tests, args: ['[swapchain_wire]'])
test('upscale', gamescope_tests, args: ['[upscale]'])
test('utils/commit_queue', gamescope_tests, args: ['[commit_queue]'])
test('utils/parsers', gamescope_tests, args: ['[parsers]'])
test('utils/process', gamescope_tests, args: ['[process]'], depends: [reaper_test_helper])
test('utils/string', gamescope_tests, args: ['[string]'])
test('utils/vblank_schedule', gamescope_tests, args: ['[vblank_schedule]'])
test('vrclient_detect', gamescope_tests, args: ['[vrclient_detect]'])

if get_option('enable_gamescope_wsi_layer')
	present_timing_layer_tests = executable(
		'present_timing_layer_tests',
		['test_present_timing.cpp', 'test_present_timing_layer.cpp', protocols_client_src, swapchain_server_header],
		dependencies: [catch2_dep, vkroots_dep, vulkan_dep, dep_xcb, dep_x11, dep_x11_xcb, glm_dep, wayland_client, wayland_server],
	)
	test('present_timing', present_timing_layer_tests, args: ['[present_timing]'])
	# WSI preferences are cached on first use; keep driver-contract fixtures
	# independent of the developer's launcher settings and their legacy aliases.
	test('present_timing_layer', present_timing_layer_tests, args: ['[present_timing_layer]'],
		env: ['GAMESCOPE_WSI_MIN_IMAGE_COUNT=3', 'GAMESCOPE_WSI_ENSURE_MIN_IMAGE_COUNT=0'])
endif

test_framegen = executable(
	'test_framegen',
	['test_framegen.cpp', srcdir / 'framegen/atomic_file.cpp'],
	include_directories: [srcdir],
	cpp_args: gamescope_cpp_args,
)
test('framegen', test_framegen)

test_framegen_capture = executable(
	'test_framegen_capture',
	['framegen_capture.cpp', srcdir / 'framegen/capture_file.cpp', srcdir / 'framegen/atomic_file.cpp'],
	include_directories: [srcdir],
	dependencies: [catch2_dep],
	cpp_args: gamescope_cpp_args,
)
test('framegen_capture', test_framegen_capture)

# Interpose only stdio in this isolated CPU test executable. Staging creation,
# descriptor cleanup, unlink and atomic replacement use the real filesystem.
test_framegen_atomic_file = executable(
	'test_framegen_atomic_file',
	['framegen_atomic_file.cpp', srcdir / 'framegen/atomic_file.cpp', srcdir / 'framegen/capture_file.cpp'],
	include_directories: [srcdir],
	dependencies: [catch2_dep],
	cpp_args: gamescope_cpp_args,
	link_args: ['-Wl,--wrap=fdopen', '-Wl,--wrap=fwrite', '-Wl,--wrap=fclose'],
)
test('framegen_atomic_file', test_framegen_atomic_file)

test_framegen_profile_io = executable(
	'test_framegen_profile_io',
	['framegen_profile_io.cpp', srcdir / 'framegen/net_profile_io.cpp'],
	include_directories: [srcdir],
	dependencies: [catch2_dep],
	cpp_args: gamescope_cpp_args,
)
test('framegen_profile_io', test_framegen_profile_io)

test_framegen_deadline = executable(
	'test_framegen_deadline',
	['framegen_deadline.cpp'],
	include_directories: [srcdir],
	dependencies: [catch2_dep],
	# The HUD tests compare hud.hpp with the shader source itself, and pin the
	# HUD wiring in rendervulkan.cpp, which no test compiles.
	cpp_args: gamescope_cpp_args + [
		'-DFRAMEGEN_HUD_SHADER_PATH="@0@"'.format(
			meson.project_source_root() / 'src' / 'shaders' / 'cs_framegen_hud.comp'),
		'-DFRAMEGEN_RENDERVULKAN_SOURCE_PATH="@0@"'.format(
			meson.project_source_root() / 'src' / 'rendervulkan.cpp'),
	],
)
test('framegen_deadline', test_framegen_deadline)

test('framegen_causal_admission', find_program('python3'),
	args: files('test_framegen_causal_admission.py'), timeout: 180)

test('framegen_device', find_program('python3'),
	args: files('test_framegen_device.py'), timeout: 180)

test('framegen_real_admission', find_program('python3'),
	args: files('test_framegen_real_admission.py'), timeout: 180)

test('wlserver_shutdown', find_program('python3'),
	args: files('test_wlserver_shutdown.py'), timeout: 90)

test('vulkan_mapped_memory', find_program('python3'),
	args: files('test_vulkan_mapped_memory.py'), timeout: 90)

test('vulkan_tmp_images', find_program('python3'),
	args: files('test_vulkan_tmp_images.py'), timeout: 180)

test('vulkan_sync2', find_program('python3'),
	args: files('test_vulkan_sync2.py'), timeout: 180)

test_framegen_learning = executable('test_framegen_learning', 'framegen_learning.cpp',
	include_directories: [srcdir], cpp_args: gamescope_cpp_args + ['-UNDEBUG'])
test('framegen_learning', test_framegen_learning)
test('framegen_learning_recording', find_program('python3'),
	args: files('test_framegen_learning.py'), timeout: 180)

test('framegen_motion_cache', find_program('python3'),
	args: files('test_framegen_motion_cache.py'), timeout: 90)

test('steamcompmgr_paint', find_program('python3'),
	args: files('test_steamcompmgr_paint.py'), timeout: 90)

test('cgroup_ownership', find_program('python3'),
	args: files('test_cgroup_ownership.py'), timeout: 90)

shader_header_dir = meson.project_build_root() / 'src' / 'gamescope.p'
test('shader_modules', find_program('python3'),
	args: [files('test_shader_modules.py'), shader_header_dir] + shader_src,
	depends: [gamescope_exe], timeout: 30)

test('ycbcr_samplers', find_program('python3'),
	args: [files('test_ycbcr_samplers.py'), shader_header_dir],
	depends: [gamescope_exe], timeout: 30)

test('backend_exports', find_program('python3'),
	args: files('test_backend_exports.py'), timeout: 90)

if sdl2_dep.found()
	test('sdl_events', find_program('python3'),
		args: files('test_sdl_events.py'), timeout: 90)
endif

if openvr_dep.found()
	test('openvr_init_input', find_program('python3'),
		args: [files('test_openvr_init_input.py'), '--build-dir', meson.project_build_root()], timeout: 90)
endif

if pipewire_dep.found()
	test('pipewire_buffers', find_program('python3'),
		args: files('test_pipewire_buffers.py'), timeout: 90)
endif

test('buffer_import', find_program('python3'),
	args: files('test_buffer_import.py'), timeout: 90)

test('env_gamescope_local', find_program('python3'),
	args: files('test_env_gamescope_local.py'), timeout: 15)

test('framegen_cli', find_program('python3'),
	args: files('test_framegen_cli.py'), timeout: 30)
test('framegen_showcase_report', find_program('python3'),
	args: files('test_framegen_showcase_report.py'), timeout: 30)

test('wayland_fullscreen', find_program('python3'),
	args: files('test_wayland_fullscreen.py'), timeout: 90)

test(
	'gpu_diagnostics',
	find_program('python3'),
	args: files('../tools/vapor-menu/test_gpu_diagnostics.py'),
	timeout: 360,
)

test_swapchain_policy = executable(
	'test_swapchain_policy',
	['test_swapchain_policy.cpp'],
	include_directories: [srcdir],
	dependencies: [catch2_dep, vulkan_dep.partial_dependency(compile_args: true, includes: true)],
	cpp_args: gamescope_cpp_args,
)
test('swapchain_policy', test_swapchain_policy)

if drm_dep.found()
	test('drm_output_tf', find_program('python3'),
		args: files('test_drm_output_tf.py'), timeout: 90)
endif

test_vblank_grid = executable(
	'test_vblank_grid',
	['test_vblank_grid.cpp'],
	include_directories: [srcdir],
	dependencies: [catch2_dep],
	cpp_args: gamescope_cpp_args,
)
test('vblank_grid', test_vblank_grid)

# NumPy is optional for offline analysis; the contract exits77 when unavailable.
test('framegen_field_model', find_program('python3'),
	args: files('test_framegen_field_model.py'), timeout: 30)

test('framegen_net_formats', find_program('python3'),
	args: files('test_framegen_net_formats.py'), timeout: 30)

test('framegen_net', find_program('python3'),
	args: files('test_framegen_net.py'), timeout: 30)

test('framegen_color_capture', find_program('python3'),
	args: files('test_framegen_color_capture.py'), timeout: 30)

test('framegen_field_capture', find_program('python3'),
	args: files('test_framegen_field_capture.py'), timeout: 30)

test('framegen_net_features', find_program('python3'),
	args: files('test_framegen_net_features.py'), timeout: 30)

test('framegen_color_metrics', find_program('python3'),
	args: files('test_framegen_color_metrics.py'), timeout: 30)

test('framegen_nested_smoke', find_program('python3'),
	args: files('test_framegen_nested_smoke.py'), timeout: 30)
