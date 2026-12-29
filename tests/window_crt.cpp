#include "window_crt.h"
#include "Utility/Timestamp.h"
#include "mode_images.h"
#include <cassert>
int main() {
    char caption[16]="Item";
    assert(sprintf_s(caption,sizeof(caption),"%s +%d",caption,3)==7);
    assert(!std::strcmp(caption,"Item +3"));
    assert(sprintf_s(caption,"%s","name")==4);
    assert(sprintf_s(caption,4,"%s","long")==-1 && caption[0]==0);
    assert(_snprintf_s(caption,4,_TRUNCATE,"%s","long")==-1 && !std::strcmp(caption,"lon"));
    char number[22];
    assert(_atoi64(_i64toa(INT64_MIN,number,10))==INT64_MIN);
    assert(windowTime(INT32_MAX)==INT32_MAX);
    assert(windowTime(std::time_t(INT32_MAX)+1)==-1);
    assert(_difftime32(100,50)==50.0);
    assert(MulDiv(7,1,2)==4 && MulDiv(-7,1,2)==-4 && MulDiv(7,1,-2)==-4 && MulDiv(5,360,1000)==2);
    assert(MulDiv(1,1,0)==-1 && MulDiv(INT32_MAX,2,1)==-1 && MulDiv(INT32_MAX,INT32_MAX,INT32_MAX)==INT32_MAX);
    // Both windings fill the same pixels, and nothing outside the bitmap is written.
    const POINT clockwise[3]={{0,0},{4,0},{0,4}}, reversed[3]={{0,0},{0,4},{4,0}}, outside[3]={{-9,-9},{40,-9},{-9,40}}, line[3]={{0,0},{2,2},{4,4}};
    std::uint32_t first[18]{},second[18]{};
    web::fillTriangle(first+1,4,4,clockwise,7);
    web::fillTriangle(second+1,4,4,reversed,7);
    assert(!std::memcmp(first,second,sizeof(first)) && first[1]==7 && first[16]==0);
    web::fillTriangle(first+1,4,4,line,9);
    assert(!std::memcmp(first,second,sizeof(first)));
    web::fillTriangle(first+1,4,4,outside,5);
    assert(first[0]==0 && first[17]==0 && first[1]==5 && first[16]==5);
    assert(!web::newBitmap(0,4) && !web::newBitmap(-1,4) && !web::newBitmap(1<<20,1<<20));
    Timestamp stamp(-1);
    const auto epoch=stamp.ToSqlTimestamp();
    assert(epoch.year==1970 && epoch.month==1 && epoch.day==1 && epoch.fraction==0);
    assert(stamp.SetDate(2024,2,29,23)==1709247600);
    assert(stamp.IsBefore(1709247601) && !stamp.IsBefore(1709247600));
    stamp.Set(INT32_MAX);
    assert(stamp.Year()==2038 && stamp.Month()==1 && stamp.Day()==19);
    assert(stamp.Hour()==3 && stamp.Minute()==14 && stamp.Second()==7);
}
