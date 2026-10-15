#include "ble_remote_content.hpp"
namespace espocket {
std::expected<void,std::string> BleRemoteContent::attach(lv_obj_t *root)
{
    root_=lv_obj_create(root); if(!root_) return std::unexpected("Remote board allocation failed");
    lv_obj_remove_style_all(root_); lv_obj_set_size(root_,466,466); lv_obj_center(root_);
    lv_obj_set_style_bg_color(root_,lv_color_hex(0x101014),0); lv_obj_set_style_bg_opa(root_,LV_OPA_COVER,0);
    for(auto &label:labels_) {
        label=lv_label_create(root_); if(!label) return std::unexpected("Remote label allocation failed");
        lv_obj_add_flag(label,LV_OBJ_FLAG_HIDDEN);
        lv_obj_set_width(label,270); lv_label_set_long_mode(label,LV_LABEL_LONG_WRAP);
        lv_obj_set_style_text_align(label,LV_TEXT_ALIGN_CENTER,0);
        lv_obj_set_style_text_color(label,lv_color_white(),0);
    }
    return {};
}
void BleRemoteContent::paint(const hid::MouseModel &model,const hid::Snapshot &status,
    const remote::Controls &controls,const std::string &host,const std::string &message)
{
    if(!root_) return;
    std::array<bool,7> used{};
    const auto commit=[&] {
        for(unsigned i=0;i<labels_.size();++i) if(visible_[i] && !used[i]) lv_obj_add_flag(labels_[i],LV_OBJ_FLAG_HIDDEN);
        visible_=used;
    };
    const auto text=[&](unsigned i,int y,const std::string &value) {
        used[i]=true;
        if(texts_[i]!=value) { texts_[i]=value; lv_label_set_text(labels_[i],value.c_str()); }
        if(!visible_[i] || positions_[i]!=y) { positions_[i]=y; lv_obj_align(labels_[i],LV_ALIGN_TOP_MID,0,y); }
        if(!visible_[i]) lv_obj_remove_flag(labels_[i],LV_OBJ_FLAG_HIDDEN);
    };
    if(controls.menu) {
        if(controls.confirming) {
            text(0,130,"忘记此电脑的配对？"); text(1,170,host);
            text(2,215,"确认忘记"); text(3,300,"取消");
        } else {
            text(0,90,"遥控设置"); text(1,135,"切换电脑 · "+(host.empty()?"未选择":host));
            text(2,180,"灵敏度 · "+std::to_string(model.state().sensitivity+1));
            text(3,225,"添加配对 / 重试"); text(4,270,"忘记所选电脑"); text(5,325,"返回触控区域");
        }
        if(!message.empty()) text(6,375,message);
        commit(); return;
    }
    const bool air=model.state().mode==hid::Mode::air;
    text(0,100,air?"空中鼠标 · 切换":"触控板 · 切换");
    const char *connection="未连接 · 打开设置";
    switch(status.phase) {
    case hid::Phase::stopping: connection="正在清理蓝牙"; break;
    case hid::Phase::starting: connection="正在启动蓝牙"; break;
    case hid::Phase::pairing: connection="请在电脑上配对 · 30 秒"; break;
    case hid::Phase::advertising: connection="等待已配对电脑连接"; break;
    case hid::Phase::connected: connection="已连接 · 等待安全订阅"; break;
    case hid::Phase::ready: connection="可以控制"; break;
    case hid::Phase::failed: connection="蓝牙启动失败 · 设置中重试"; break;
    default: break;
    }
    text(1,155,connection);
    text(2,225,air?(!model.state().imu_available?"IMU 不可用":model.state().calibrating?"保持静止，正在校准":"转动移动 · 长按拖动"):
         "内圈移动 · 外圈滚轮\n轻点点击 · 双指右键\n静止长按后拖动");
    text(3,355,"电脑与设置"); if(!message.empty()) text(4,305,message);
    commit();
}
void BleRemoteContent::detach() noexcept { root_=nullptr; labels_={}; texts_={}; positions_={}; visible_={}; }
}
