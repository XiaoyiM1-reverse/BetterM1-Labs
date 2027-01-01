cmake_minimum_required(VERSION 3.21)
set(FW_PROFILE OFFLINE CACHE STRING "Firmware profile: OFFLINE or BOARD")
set_property(CACHE FW_PROFILE PROPERTY STRINGS OFFLINE BOARD)
if(DEFINED FW_DIRECTORY_PROFILE AND NOT FW_DIRECTORY_PROFILE STREQUAL FW_PROFILE)
  message(FATAL_ERROR "Profile mismatch: use a separate build directory")
endif()
set(FW_DIRECTORY_PROFILE "${FW_PROFILE}" CACHE INTERNAL "Build tree identity")
if(FW_PROFILE STREQUAL "BOARD")
  # No board profile has been reviewed. Never accept user-supplied paths as approval.
  file(WRITE "${CMAKE_BINARY_DIR}/manifest.json" [=[{
    "profile":"BOARD", "board":"3.2-f2", "status":"BLOCKED",
    "release_allowed":false, "artifact":null, "verified_config":null,
    "reason":"NO_APPROVED_BOARD_PROFILE",
    "B04":"NO_VERIFIED_CP15_POLICY", "B06":"EXTERNAL_BLOCKED", "B07":"EXTERNAL_BLOCKED",
    "blockers":["B01","B02","B03","B04","B05","B06","B07"]
  }
]=])
  message(FATAL_ERROR "BOARD BLOCKED: NO_APPROVED_BOARD_PROFILE; no target generated")
elseif(NOT FW_PROFILE STREQUAL "OFFLINE")
  message(FATAL_ERROR "Unknown FW_PROFILE")
endif()
project(BetterM1Firmware LANGUAGES C ASM)

if(NOT CMAKE_C_COMPILER MATCHES "arm-none-eabi")
  message(FATAL_ERROR "Use cmake --preset arm-release or arm-local")
endif()

include(FetchContent)
FetchContent_Declare(betterm1_sdk
  GIT_REPOSITORY https://github.com/XiaoyiM1-reverse/BetterM1-SDK.git
  GIT_TAG 5a34f5dddcf6dd92bf208eed493ea90259cbea55)
set(BETTERM1_TRACE ON)
FetchContent_MakeAvailable(betterm1_sdk)
message(STATUS "BetterM1-SDK source: ${betterm1_sdk_SOURCE_DIR}")

add_executable(firmware startup/reset.S app/main.c app/telemetry.c)
target_compile_options(betterm1_trace PRIVATE -Os -ffunction-sections)
target_link_libraries(firmware PRIVATE BetterM1::BSP BetterM1::Trace)
target_compile_options(firmware PRIVATE -Wall -Wextra -Werror)
set(layout "${CMAKE_CURRENT_SOURCE_DIR}/linker/model.ld")
set_target_properties(firmware PROPERTIES OUTPUT_NAME MAIN SUFFIX .ELF LINK_DEPENDS "${layout}")
target_link_options(firmware PRIVATE -nostdlib -Wl,--gc-sections,--build-id=none
  "-Wl,-Map,${CMAKE_CURRENT_BINARY_DIR}/MAIN.map" "-T${layout}")

# Capture binutils output without relying on shell redirection or host locale.
set(reports "${CMAKE_CURRENT_SOURCE_DIR}/cmake/reports.cmake")
set_property(TARGET firmware APPEND PROPERTY LINK_DEPENDS "${reports}")
add_custom_command(TARGET firmware POST_BUILD
  BYPRODUCTS MAIN.map MAIN.lst MAIN.sym MAIN.readelf.txt
  COMMAND "${CMAKE_COMMAND}" "-DOBJDUMP=${CMAKE_OBJDUMP}" "-DNM=${CMAKE_NM}"
          "-DREADELF=${CMAKE_READELF}" "-DELF=$<TARGET_FILE:firmware>" -P "${reports}"
  VERBATIM)

option(FW_VERIFY_MODEL "Run model tests and package the offline ELF" OFF)
if(FW_VERIFY_MODEL)
  find_package(Python3 REQUIRED COMPONENTS Interpreter)
  add_custom_target(verify_offline ALL
    COMMAND "${Python3_EXECUTABLE}" -B "${CMAKE_CURRENT_SOURCE_DIR}/tests/profile_build.py" "$<TARGET_FILE:firmware>"
    DEPENDS firmware VERBATIM)
endif()
