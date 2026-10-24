      ! f2py -c -m read_discharge read_discharge.F90 --fcompiler=gnu95
      ! f2py3 -c -m read_discharge read_discharge.F90 --fcompiler=gnu95
      subroutine read_discharge(ix1, iy1, ix2, iy2, ndays, foutflw,nXX, nYY, dis)
! ===============================================
      implicit none
      integer,intent(IN)                :: ix1,iy1
      integer,intent(IN)                :: ix2,iy2
      integer,intent(IN)                :: ndays
      integer,intent(IN)                :: nXX, nYY
      character*128,intent(IN)              :: foutflw
      real,dimension(ndays),intent(OUT) :: dis

      real,dimension(nXX,nYY)           :: outflw
      integer                           :: irec
      integer                           :: ix1_sno,ix2_sno,iy1_sno,iy2_sno


      open(12, file=foutflw, form='unformatted', access='direct', &
          & recl=4*nXX*nYY)
      
      do irec = 1,ndays
          read(12,rec=irec) outflw
          ix1_sno = ix1 + 1
          iy1_sno = iy1 + 1
          iy2_sno = iy2 + 1
          ix2_sno = ix2 + 1
          if (ix2_sno .GT. 0 .and. iy2_sno .GT. 0 ) then
            dis(irec)=outflw(ix1_sno,iy1_sno) + outflw(ix2_sno,iy2_sno)
          else
            dis(irec)=outflw(ix1_sno,iy1_sno)
          end if 
          !print *, irec, dis(irec)
      end do

      close(12)
      end subroutine read_discharge

      subroutine read_discharge_multi(sno,ix1, iy1, ix2, iy2, ndays, foutflw,nXX, nYY, dis)
! ===============================================
      implicit none
      integer,intent(IN)                                :: sno
      integer,dimension(sno),intent(IN)                :: ix1,iy1
      integer,dimension(sno),intent(IN)                :: ix2,iy2
      integer,intent(IN)                :: ndays
      integer,intent(IN)                :: nXX, nYY
      character*128,intent(IN)              :: foutflw
      real,dimension(sno,ndays),intent(OUT) :: dis

      real,dimension(nXX,nYY)           :: outflw
      integer                           :: irec
      integer                           :: isno, ix1_sno,ix2_sno,iy1_sno,iy2_sno
      integer                           :: flag


      dis(:,:) = -999
      open(12, file=foutflw, form='unformatted', access='direct', &
          & recl=4*nXX*nYY)

          do isno = 1, sno
              ix1_sno = ix1(isno)+1
              ix2_sno = ix2(isno)+1
              iy1_sno = iy1(isno)+1
              iy2_sno = iy2(isno)+1
              if (ix1_sno .GT. 0 .and. iy1_sno .GT. 0 .and. ix1_sno .LT. nXX .and. iy1_sno .LT. nYY)  then 
                  if (ix2_sno .GT. 0 .and. iy2_sno .GT. 0 .and. ix2_sno .LT. nXX .and. iy2_sno .LT. nYY) then
                    flag = 1
                  else
                    flag = 2
                  end if 
              else
                  flag = 3
              endif
              !print *, irec, dis(irec)
          enddo
    
      do irec = 1,ndays
          read(12,rec=irec) outflw
          do isno = 1, sno
              ix1_sno = ix1(isno)+1
              ix2_sno = ix2(isno)+1
              iy1_sno = iy1(isno)+1
              iy2_sno = iy2(isno)+1
              if (ix1_sno .GT. 0 .and. iy1_sno .GT. 0 .and. ix1_sno .LT. nXX .and. iy1_sno .LT. nYY)  then 
                  if (ix2_sno .GT. 0 .and. iy2_sno .GT. 0 .and. ix2_sno .LT. nXX .and. iy2_sno .LT. nYY) then
                    dis(isno,irec)=outflw(ix1_sno,iy1_sno) + outflw(ix2_sno,iy2_sno)
                  else
                    dis(isno,irec)=outflw(ix1_sno,iy1_sno)
                  end if 
              endif
              !print *, irec, dis(irec)
          end do
      enddo

      close(12)
      end subroutine read_discharge_multi



      subroutine read_dph_multi(sno,ix1, iy1, ix2, iy2, ndays, foutflw,nXX, nYY, dis)
      ! Difference between 
! ===============================================
      implicit none
      integer,intent(IN)                                :: sno
      integer,dimension(sno),intent(IN)                :: ix1,iy1
      integer,dimension(sno),intent(IN)                :: ix2,iy2
      integer,intent(IN)                :: ndays
      integer,intent(IN)                :: nXX, nYY
      character*128,intent(IN)              :: foutflw
      real,dimension(sno,ndays),intent(OUT) :: dis

      real,dimension(nXX,nYY)           :: outflw
      integer                           :: irec
      integer                           :: isno, ix1_sno,ix2_sno,iy1_sno,iy2_sno


      dis(:,:) = -999
      open(12, file=foutflw, form='unformatted', access='direct', &
          & recl=4*nXX*nYY)
    
      do irec = 1,ndays
          read(12,rec=irec) outflw
          do isno = 1, sno
              ix1_sno = ix1(isno)+1
              ix2_sno = ix2(isno)+1
              iy1_sno = iy1(isno)+1
              iy2_sno = iy2(isno)+1
              if (ix1_sno .GT. 0 .and. iy1_sno .GT. 0 .and. ix1_sno .LT. nxx .and. iy1_sno .LT. nyy)  then 
                  if (ix2_sno .GT. 0 .and. iy2_sno .GT. 0 .and. ix2_sno .LT. nxx .and. iy2_sno .LT. nyy) then
                    dis(isno,irec)= (outflw(ix1_sno,iy1_sno) + outflw(ix2_sno,iy2_sno)) / 2.
                  else
                    dis(isno,irec)=outflw(ix1_sno,iy1_sno)
                  end if 
              endif
              !print *, irec, dis(irec)
          end do
      enddo

      close(12)
      end subroutine read_dph_multi

      !subroutine baseflow_f90()
