zephyr_library()
zephyr_include_directories(include)
zephyr_library_include_directories(${CMAKE_SOURCE_DIR}/include)
zephyr_library_sources(src/behavior_host_os.c)
