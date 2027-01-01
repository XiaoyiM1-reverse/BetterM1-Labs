#include "yl_online.h"
#include "demo.h"
#include "fields.h"
volatile uint32_t slot_result;
static uint32_t start;
void demo_init(uint32_t session, uint32_t now) { (void)session; start=now; }
bool demo_poll(uint32_t now, bool connected) { (void)connected; return now-start<30000u; }
void yl_disconnect(void) {}
int yl_request(uint8_t type,const uint8_t *p,size_t n,uint8_t *out,size_t *len)
{
    if (type!=0x20 || n!=4 || p[0]!='S' || p[1]!='L' || p[2]!='T' || p[3]!='1')
        return YL_UNSUPPORTED;
    if (slot_result!=*fields[2]) return YL_STATE;
    for (unsigned i=0;i<sizeof fields/sizeof fields[0];++i) {
        uint32_t v=*fields[i];
        for(unsigned j=0;j<4;++j) out[4*i+j]=(uint8_t)(v>>(8*j));
    }
    *len=sizeof fields;
    return YL_OK;
}
