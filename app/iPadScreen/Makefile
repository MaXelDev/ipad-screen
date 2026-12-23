TARGET := iphone:clang:9.3:9.0
ARCHS := armv7
include $(THEOS)/makefiles/common.mk

APPLICATION_NAME = iPadScreen
iPadScreen_FILES = main.m AppDelegate.m RootViewController.m H264Sink.m DataSink.m
iPadScreen_FRAMEWORKS = UIKit CoreGraphics QuartzCore AVFoundation CoreMedia VideoToolbox
iPadScreen_CFLAGS = -fobjc-arc -Wno-deprecated-declarations
iPadScreen_LDFLAGS = -Wl,-undefined,dynamic_lookup
iPadScreen_PRIVATE_FRAMEWORKS =

include $(THEOS)/makefiles/application.mk
