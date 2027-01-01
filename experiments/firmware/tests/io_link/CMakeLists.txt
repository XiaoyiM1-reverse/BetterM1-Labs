cmake_minimum_required(VERSION 3.21)
set(CMAKE_TOOLCHAIN_FILE "${CMAKE_CURRENT_LIST_DIR}/../../cmake/arm-none-eabi.cmake")
project(IOLink C)
find_program(SIZE arm-none-eabi-size REQUIRED)
set(SDK "${CMAKE_CURRENT_SOURCE_DIR}/../../../../../BetterM1-SDK" CACHE PATH "Local SDK checkout")
set(BETTERM1_TINYUSB ON)
set(BETTERM1_USB_BACKEND FOTG210 CACHE STRING "USB backend" FORCE)
# Offline descriptor placeholders, not identifiers for hardware.
set(BETTERM1_USB_VID 0)
set(BETTERM1_USB_PID 0)
add_compile_options(-Os -Wall -Wextra -Werror)
add_subdirectory("${SDK}" sdk EXCLUDE_FROM_ALL)

foreach(mode usb sd both)
  add_executable(${mode} probe.c)
  set_target_properties(${mode} PROPERTIES SUFFIX .rel)
  if(NOT mode STREQUAL "sd")
    target_compile_definitions(${mode} PRIVATE USB)
    target_link_libraries(${mode} PRIVATE BetterM1::CDC BetterM1::USBPhysical)
  endif()
  if(NOT mode STREQUAL "usb")
    target_compile_definitions(${mode} PRIVATE SD)
    target_link_libraries(${mode} PRIVATE BetterM1::BSP)
  endif()
  target_link_options(${mode} PRIVATE -nostdlib -r -Wl,--gc-sections,-u,io_roots,-Map,${mode}.sdk.map)
  add_custom_target(${mode}_check ALL
    COMMAND ${CMAKE_COMMAND} -E echo "${mode}: unresolved before libc/libgcc"
    COMMAND ${CMAKE_NM} -u $<TARGET_FILE:${mode}>
    COMMAND ${CMAKE_C_COMPILER} -mcpu=arm926ej-s -marm -mfloat-abi=soft -nostdlib
      -Wl,--gc-sections,-u,io_roots,-e,0,-Map,${mode}.map $<TARGET_FILE:${mode}>
      -Wl,--start-group -lc -lgcc -Wl,--end-group -o ${mode}.elf
    COMMAND ${SIZE} $<TARGET_FILE:${mode}> ${mode}.elf
    COMMAND ${CMAKE_COMMAND} -DNM=${CMAKE_NM} -DMODE=${mode} -P ${CMAKE_CURRENT_SOURCE_DIR}/check.cmake
    VERBATIM)
endforeach()
