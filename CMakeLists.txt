cmake_minimum_required(VERSION 3.16)
project(BinariusCLI VERSION 1.2.0 LANGUAGES CXX)
if(CMAKE_SYSTEM_NAME STREQUAL "Windows")
  if(NOT CMAKE_SIZEOF_VOID_P EQUAL 8)
    message(FATAL_ERROR "The Windows clients require x64.")
  endif()
elseif(NOT CMAKE_SYSTEM_NAME STREQUAL "Linux")
  message(FATAL_ERROR "The process launcher requires Linux or Windows x64.")
endif()

function(configure_console target)
  target_compile_features(${target} PRIVATE cxx_std_17)
  set_target_properties(${target} PROPERTIES CXX_EXTENSIONS OFF)
  if(MINGW)
    target_link_options(${target} PRIVATE -municode)
  endif()
endfunction()

add_executable(binarius cli.cpp)
add_executable(binarius-inferer cli.cpp)
target_compile_definitions(binarius-inferer PRIVATE MODE_LAUNCHER=1)
foreach(client IN ITEMS binarius binarius-inferer)
  configure_console(${client})
endforeach()
add_custom_target(cli-package ALL
  COMMAND "${CMAKE_COMMAND}" -E copy_directory
    "${CMAKE_CURRENT_SOURCE_DIR}/binarius_cli" "$<TARGET_FILE_DIR:binarius>/binarius_cli"
  DEPENDS binarius VERBATIM)
install(DIRECTORY binarius_cli DESTINATION bin FILES_MATCHING PATTERN "*.py")
install(FILES docs/chat.md docs/registry.md docs/store.md docs/commands.md docs/infinity.md
        DESTINATION share/doc/binarius-cli/docs)
install(TARGETS binarius binarius-inferer RUNTIME DESTINATION bin)
install(FILES LICENSE README.md DESTINATION share/doc/binarius-cli)
install(DIRECTORY docs/assets DESTINATION share/doc/binarius-cli/docs
        FILES_MATCHING PATTERN "*.svg" PATTERN "*.png")
include(CTest)
if(BUILD_TESTING)
  if(WIN32)
    find_package(Python3 3.10 REQUIRED COMPONENTS Interpreter)
    add_executable(cli-probe tests/windows_probe.cpp)
    configure_console(cli-probe)
    add_test(NAME cli-contract COMMAND "${Python3_EXECUTABLE}" -IB
      "${CMAKE_CURRENT_SOURCE_DIR}/tests/windows_contract.py"
      "$<TARGET_FILE:binarius>" "$<TARGET_FILE:binarius-inferer>" "$<TARGET_FILE:cli-probe>")
  else()
    find_package(Python3 3.10 REQUIRED COMPONENTS Interpreter)
    add_test(NAME cli-contract COMMAND "${Python3_EXECUTABLE}" -IB
      "${CMAKE_CURRENT_SOURCE_DIR}/tests/contract.py"
      "$<TARGET_FILE:binarius>" "$<TARGET_FILE:binarius-inferer>")
  endif()
endif()
if(BUILD_TESTING)
  add_test(NAME commands COMMAND "${Python3_EXECUTABLE}" -IB
    "${CMAKE_CURRENT_SOURCE_DIR}/tests/commands.py" "$<TARGET_FILE:binarius>")
  add_test(NAME python-contract COMMAND "${Python3_EXECUTABLE}" -B -m unittest discover
    -s tests -p "test_*.py")
  set_tests_properties(python-contract PROPERTIES WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}")
endif()
