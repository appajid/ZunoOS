#pragma once
#include <algorithm>

namespace zuno_wallpapers {
// Desktop geometry shared by painting, accessibility and pointer selection.
// Reserve the existing status line and dock before sizing gallery rows.
struct GalleryLayout {
 static constexpr int top=158,cell_width=184,card_width=176,gap=16;
 int columns,rows,card_height,row_pitch,caption_y;
 GalleryLayout(int width,int height,int count=10)
  :columns(std::clamp((width-64)/cell_width,1,5)),rows(std::max(1,(count+columns-1)/columns)),
   card_height(std::clamp((height-142-top-(rows-1)*gap)/rows,52,140)),
   row_pitch(card_height+gap),caption_y(top+rows*row_pitch){}
 int x(int index)const{return 32+(index%columns)*cell_width;}
 int y(int index)const{return top+(index/columns)*row_pitch;}
 int image_height()const{return std::min(90,card_height-50);}
 double image_width()const{return image_height()*160.0/90.0;}
};
}
