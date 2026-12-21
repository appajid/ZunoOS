#pragma once
#include <cairo/cairo.h>
#include "system-info.hpp"
#include "input-client.hpp"
#include <string>
#include <vector>
#include <chrono>
class Desktop {
 zuno_input::Client input_;bool language_menu_{};int language_focus_{};void show_languages();
 int wallpaper_id_{},wallpaper_focus_{},wallpaper_columns_{5};void show_wallpapers();void select_wallpaper(int);
 bool menu_open_{};int menu_selection_{};void activate_menu(int);
 bool system_request_{},system_valid_{};int system_return_{},system_field_{-1};zuno_system::Snapshot system_;void show_system();void refresh_system();void leave_system();void save_system_report();
 std::string runtime_state_;
 bool runtime_confirm_{},runtime_primary_{};
 void runtime_action(bool primary);
 void runtime_reply(bool ok);
 enum class UpdateView { choose, confirm, progress, ready };
 UpdateView update_view_{UpdateView::choose};
 std::vector<std::string> update_files_;
 std::string selected_bundle_, update_request_;
 int update_index_{};
 bool update_poll_{};
 bool update_waiting() const { return update_poll_ && page==18 && update_view_==UpdateView::progress; }
 void show_updates(); void update_action(); void update_reply(bool ok);
 std::vector<std::string> trash_entries_;std::vector<bool> trash_dirs_;
 int trash_selection_{-1},trash_first_{},trash_focus_{};bool trash_keyboard_{};
 std::string trash_name_,trash_preview_;
 void show_trash();void list_trash();void select_trash(int);void preview_trash();void recover_trash();bool trash_key(unsigned,const std::string&,bool,bool);

 int focus_{},focus_page_{-1},help_return_{},help_field_{-1},help_sheet_{};bool focus_visible_{};
 enum class Removal { Zip, Android, Editor };
 Removal removing_{Removal::Zip};
 bool delete_app_data_{}, removal_pending_{}, removal_submit_{}, removal_query_{};
 int removal_focus_{};
 void review_removal(Removal app);
 void removal_action(int item);
 std::string removal_task() const;
 std::string installer_name_, last_click_path_;
 uint32_t last_click_ms_{};
 std::chrono::steady_clock::time_point next_install_check_{};
 bool npp_selected_{}, npp_installed_{};
 bool apk_selected_{}, apk_installed_{}, zip_installed_{}, install_pending_{}, installer_query_{}, installer_submit_{}, cancel_focus_{};
 bool selected_installed() const { return npp_selected_ ? npp_installed_ : apk_selected_ ? apk_installed_ : zip_installed_; }
 void confirm_installer();
 void windows_action(int);void network_action(int);void audio_action(int);bool panel_key(unsigned,const std::string&,bool,bool);
 void show_help();bool focus_key(unsigned,bool);void focus_activate();int focus_count()const;
 std::string controls_path_;bool status_request_{};int quick_return_{};void show_quick();void quick_action(int);
 int socket_{-1},dir_{-1},undo_parent_{-1},first_{},rows_{12}; unsigned trash_serial_{},preference_serial_{};
 std::vector<std::string> recent_;int recent_selection_{};std::string recent_preview_,recent_opened_path_;
 bool commit_recent(const std::vector<std::string>&);bool remember(const std::string&);bool update_recent(const std::string&,const std::string&);void show_recent();void open_recent();void clear_recent();std::string relative_name(const std::string&)const;bool preview_file(int,const std::string&);
 std::string undo_name_,undo_entry_;std::vector<std::string> notices_;
 int root_fd()const{return parents_.empty()?dir_:parents_.front();}void set_light(bool);void set_wallpaper(bool);void show_appearance();
 void search_key(unsigned,const std::string&,bool);void search_refresh();void restore_trash();void notify();void reveal();void wallpaper();std::vector<int> parents_;std::vector<std::string> names_;std::vector<bool> dirs_;std::vector<std::string> path_;
 std::string response_;std::chrono::steady_clock::time_point deadline_{};
 void request(const std::string&);void list(bool reset=false);void focus_file(const std::string&);void open_file();void file_action(int);void activate(int);
public:
 void show_runtime();
 void refresh_input(){input_.request();}
 bool input_pending()const{return input_.fd()>=0;}void request_input(int id){input_.request(id);}
 bool input_available()const{return input_.available;}int input_selected()const{return input_.selected;}
 bool input_durable()const{return input_.status=="Keyboard selection saved";}
 bool language_menu_visible()const{return language_menu_;}
 int wallpaper_id()const{return wallpaper_id_;}
 size_t trash_count()const{return trash_entries_.size();}int trash_selection()const{return trash_selection_;}
 const std::string& trash_entry(size_t i)const{return trash_entries_.at(i);}
 const std::string& recovery_name()const{return trash_name_;}const std::string& trash_preview()const{return trash_preview_;}
 int keyboard_focus()const{return focus_;}bool keyboard_focus_visible()const{return focus_visible_;}int guide_sheet()const{return help_sheet_;}
 int page{},field{-1},selection{};bool changed{},launch_settings{},theme{},light{};
 const std::string& recent_preview()const{return recent_preview_;}
 size_t recent_count()const{return recent_.size();}const std::string& recent_path(size_t i)const{return recent_.at(i);}
 std::string query;size_t visible_count()const{return names_.size();}size_t folder_depth()const{return path_.size();}
 std::string status="Ready",name="New folder",editor="Welcome to ZunoOS.\n",ssid,secret,interface="wlp3s0",preview;
 std::string info="Refresh to read network and audio status.";int volume{30};std::string pending_power;
 bool logout_requested{},launch_keyboard_settings{},show_notifications{};size_t notification_count{};void close_menu(){menu_open_=false;language_menu_=false;}bool menu_visible()const{return menu_open_;}
 bool quick_valid{};std::string quick_network,quick_audio;
 explicit Desktop(const char* root="/var/lib/zuno-user",const char* controls="/run/zuno-controls/socket");~Desktop();int fd()const{return input_.fd()>=0?input_.fd():socket_;}int timeout()const;void pump();void click(double,double,int,int,uint32_t event_ms=0);void key(unsigned,const std::string&,bool,bool shift=false,bool alt=false);void draw(cairo_t*,int,int,cairo_surface_t*);
};
