cmake_minimum_required(VERSION 3.22)
project(zunoos-shell VERSION 0.1 LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_AUTOMOC ON)
set(CMAKE_AUTORCC ON)

find_package(Qt6 6.4 REQUIRED COMPONENTS Widgets DBus Svg WaylandClient Network Xml)
# Debian 13 ships LayerShellQt 6.3. Without it (development hosts) the
# panels run as normal windows that labwc places with window rules.
find_package(LayerShellQt CONFIG QUIET)

add_library(zunoshell STATIC
    common/theme.cpp
    common/apps.cpp
    common/toplevels.cpp
    common/panel.cpp
    common/glyphs.cpp
    resources/shell.qrc)
qt6_generate_wayland_protocol_client_sources(zunoshell FILES
    ${CMAKE_CURRENT_SOURCE_DIR}/protocols/wlr-foreign-toplevel-management-unstable-v1.xml)
target_include_directories(zunoshell PUBLIC common ${CMAKE_CURRENT_BINARY_DIR})
target_link_libraries(zunoshell PUBLIC Qt6::Widgets Qt6::DBus Qt6::Svg Qt6::WaylandClient Qt6::GuiPrivate)
if(LayerShellQt_FOUND)
    target_compile_definitions(zunoshell PUBLIC ZUNO_LAYER_SHELL=1)
    target_link_libraries(zunoshell PUBLIC LayerShellQt::Interface)
endif()

add_executable(zuno-menubar menubar/main.cpp menubar/menubar.cpp menubar/status.cpp menubar/controlcentre.cpp)
target_link_libraries(zuno-menubar PRIVATE zunoshell)

add_executable(zuno-dock dock/main.cpp dock/dock.cpp)
target_link_libraries(zuno-dock PRIVATE zunoshell)

add_executable(zuno-spotlight spotlight/main.cpp spotlight/spotlight.cpp spotlight/filesearch.cpp spotlight/calc.cpp)
target_link_libraries(zuno-spotlight PRIVATE zunoshell Qt6::Network)

add_executable(zuno-notify notify/main.cpp notify/notify.cpp)
target_link_libraries(zuno-notify PRIVATE zunoshell)

add_executable(zuno-settings settings/main.cpp settings/ui.cpp settings/pages.cpp settings/system.cpp settings/setup.cpp settings/users.cpp settings/region.cpp settings/access.cpp settings/update.cpp settings/backup.cpp settings/printers.cpp settings/privacy.cpp settings/input.cpp settings/prefs.cpp)
target_link_libraries(zuno-settings PRIVATE zunoshell Qt6::Xml Qt6::Network)

add_executable(zuno-installer installer/main.cpp installer/installer.cpp)
target_link_libraries(zuno-installer PRIVATE zunoshell)

add_executable(zuno-greeter greeter/main.cpp greeter/greeter.cpp)
target_link_libraries(zuno-greeter PRIVATE zunoshell Qt6::Network)

add_executable(zuno-appcenter appcenter/main.cpp appcenter/catalog.cpp)
target_link_libraries(zuno-appcenter PRIVATE zunoshell Qt6::Network)

add_executable(zuno-windows windows/main.cpp)
target_link_libraries(zuno-windows PRIVATE zunoshell)

add_executable(zuno-android android/main.cpp)
target_link_libraries(zuno-android PRIVATE zunoshell)

add_executable(test-calc tests/test_calc.cpp spotlight/calc.cpp)
target_include_directories(test-calc PRIVATE spotlight)
target_link_libraries(test-calc PRIVATE Qt6::Core)

install(TARGETS zuno-menubar zuno-dock zuno-spotlight zuno-notify zuno-settings zuno-installer zuno-greeter zuno-appcenter zuno-windows zuno-android RUNTIME DESTINATION bin)
install(FILES spotlight/zuno-spotlight.desktop settings/zuno-settings.desktop appcenter/zuno-appcenter.desktop windows/zuno-windows.desktop android/zuno-android.desktop DESTINATION share/applications)
install(FILES dock/dock.conf DESTINATION /etc/xdg/zunoos)
