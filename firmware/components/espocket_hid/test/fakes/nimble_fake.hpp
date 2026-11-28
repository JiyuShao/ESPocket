#pragma once
#include <array>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <functional>
#include <vector>
#define MYNEWT_VAL(x) 3
#define BLE_HS_CONN_HANDLE_NONE 0xffff
#define BLE_HS_EALREADY 2
#define BLE_HS_ENOTCONN 3
#define BLE_ERR_REM_USER_CONN_TERM 0x13
#define BLE_UUID16_INIT(x) {{16},x}
struct ble_uuid_t {int type;};
struct ble_uuid16_t {ble_uuid_t u;uint16_t value;};
inline uint16_t ble_uuid_u16(const ble_uuid_t*u){return reinterpret_cast<const ble_uuid16_t*>(u)->value;}
#define BLE_GATT_SVC_TYPE_PRIMARY 1
#define BLE_ATT_F_READ 1
#define BLE_ATT_F_READ_ENC 2
#define BLE_GATT_CHR_F_READ 1
#define BLE_GATT_CHR_F_READ_ENC 2
#define BLE_GATT_CHR_F_WRITE_NO_RSP 4
#define BLE_GATT_CHR_F_WRITE_ENC 8
#define BLE_GATT_CHR_F_NOTIFY 16
#define BLE_GATT_ACCESS_OP_READ_DSC 1
#define BLE_GATT_ACCESS_OP_READ_CHR 2
#define BLE_GATT_ACCESS_OP_WRITE_CHR 3
#define BLE_ATT_ERR_UNLIKELY 10
#define BLE_ATT_ERR_INSUFFICIENT_RES 11
#define BLE_ATT_ERR_READ_NOT_PERMITTED 12
#define BLE_ATT_ERR_WRITE_NOT_PERMITTED 13
#define BLE_ATT_ERR_INVALID_ATTR_VALUE_LEN 14
struct os_mbuf {std::vector<uint8_t> bytes;};
struct ble_gatt_chr_def;
struct ble_gatt_dsc_def;
struct ble_gatt_access_ctxt {int op;os_mbuf*om;const ble_gatt_chr_def*chr;const ble_gatt_dsc_def*dsc;};
using access_fn=int(*)(uint16_t,uint16_t,ble_gatt_access_ctxt*,void*);
struct ble_gatt_dsc_def {const ble_uuid_t*uuid;int att_flags;access_fn access_cb;void*arg;};
struct ble_gatt_chr_def {const ble_uuid_t*uuid;access_fn access_cb;void*arg;int flags;uint16_t*val_handle;const ble_gatt_dsc_def*descriptors;};
struct ble_gatt_svc_def {int type;const ble_uuid_t*uuid;const ble_gatt_chr_def*characteristics;};
struct ble_addr_t {uint8_t type=0;uint8_t val[6]{};};
struct ble_gap_conn_desc {uint16_t conn_handle=7;ble_addr_t peer_id_addr;struct{bool encrypted=false,bonded=false;}sec_state;};
#define BLE_GAP_EVENT_CONNECT 1
#define BLE_GAP_EVENT_DISCONNECT 2
#define BLE_GAP_EVENT_ENC_CHANGE 3
#define BLE_GAP_EVENT_SUBSCRIBE 4
#define BLE_GAP_EVENT_NOTIFY_TX 5
struct ble_gap_event {
 int type;
 struct{int status;uint16_t conn_handle;}connect{},enc_change{};
 struct{ble_gap_conn_desc conn;}disconnect{};
 struct{uint16_t conn_handle,attr_handle;int cur_notify;}subscribe{};
 struct{uint16_t conn_handle,attr_handle;int status;bool indication;}notify_tx{};
};
inline std::function<void(ble_gap_event*)> notify_callback;
inline unsigned notify_attempts=0;
inline const ble_gatt_svc_def*registered=nullptr;
inline ble_gap_conn_desc connection{};
inline std::vector<ble_addr_t>bonds;
inline std::vector<std::array<uint8_t,4>> notifications;
inline bool fail_notify=false,fail_alloc=false;
inline int terminations=0,security_requests=0;
inline uint64_t fake_now=1000000;
inline int64_t esp_timer_get_time(){return fake_now;}
inline int ble_gatts_count_cfg(const ble_gatt_svc_def*){return 0;}
inline int ble_gatts_add_svcs(const ble_gatt_svc_def*s){registered=s;*s[0].characteristics[3].val_handle=42;return 0;}
inline int ble_store_util_bonded_peers(ble_addr_t*out,int*n,int cap){*n=static_cast<int>(bonds.size());if(*n>cap)return -1;for(int i=0;i<*n;i++)out[i]=bonds[i];return 0;}
inline int ble_store_util_delete_peer(const ble_addr_t*a){for(auto it=bonds.begin();it!=bonds.end();++it)if(std::memcmp(&*it,a,sizeof(*a))==0){bonds.erase(it);return 0;}return -1;}
inline os_mbuf*ble_hs_mbuf_from_flat(const void*data,uint16_t n){if(fail_alloc)return nullptr;auto*b=new os_mbuf;auto*p=static_cast<const uint8_t*>(data);b->bytes.assign(p,p+n);return b;}
inline int ble_gatts_notify_custom(uint16_t handle,uint16_t attr,os_mbuf*b){
 const int result=(handle!=7||attr!=42||fail_notify)?-1:0;
 if(!result){std::array<uint8_t,4>a{};std::copy(b->bytes.begin(),b->bytes.end(),a.begin());notifications.push_back(a);}
 delete b;++notify_attempts;
 // ESP-IDF 6.0.1 ble_gattc.c calls ble_gap_notify_tx_event synchronously on
 // success and error; ble_gap.c calls the connection callback before return.
 if(notify_callback){ble_gap_event e{};e.type=BLE_GAP_EVENT_NOTIFY_TX;e.notify_tx={handle,attr,result,false};notify_callback(&e);}
 return result;
}
inline int ble_gap_terminate(uint16_t,int){++terminations;return 0;}
inline int ble_gap_conn_find(uint16_t h,ble_gap_conn_desc*d){if(h!=connection.conn_handle)return -1;*d=connection;return 0;}
inline int ble_gap_security_initiate(uint16_t){++security_requests;return 0;}
inline int os_mbuf_append(os_mbuf*b,const void*p,size_t n){auto*d=static_cast<const uint8_t*>(p);b->bytes.insert(b->bytes.end(),d,d+n);return 0;}
inline int os_mbuf_copydata(os_mbuf*b,size_t start,size_t n,void*out){if(start+n>b->bytes.size())return -1;std::memcpy(out,b->bytes.data()+start,n);return 0;}
#define OS_MBUF_PKTLEN(b) ((b)->bytes.size())
